from contextlib import asynccontextmanager
import sys
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import CORS_ALLOWED_ORIGINS, MAX_REQUEST_SIZE_BYTES  # noqa: E402
from database.connection import init_db  # noqa: E402
from ml.predictor import predictor  # noqa: E402
from routes.api import router as api_router  # noqa: E402


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    predictor.load()
    yield


app = FastAPI(
    title="JobShield API",
    description="AI-Powered Fake Job Posting Detection REST API trained on EMSCAD.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


@app.middleware("http")
async def security_and_payload_limit_middleware(request: Request, call_next):
    # Enforce request body size limit against oversized payload attacks
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_REQUEST_SIZE_BYTES:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={
                        "error": "Payload Too Large",
                        "detail": f"Request payload exceeds the {MAX_REQUEST_SIZE_BYTES // 1024} KB security limit.",
                    },
                )
        except ValueError:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Bad Request", "detail": "Invalid Content-Length header."},
            )

    if request.method in {"POST", "PUT", "PATCH"}:
        body = await request.body()
        if len(body) > MAX_REQUEST_SIZE_BYTES:
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content={
                    "error": "Payload Too Large",
                    "detail": f"Request payload exceeds the {MAX_REQUEST_SIZE_BYTES // 1024} KB security limit.",
                },
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    field_errors = []
    for err in exc.errors():
        loc_parts = [str(p) for p in err.get("loc", []) if p != "body"]
        field_name = ".".join(loc_parts) if loc_parts else "request"
        msg = err.get("msg", "Invalid input.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        field_errors.append({"field": field_name, "message": msg})

    summary_msg = field_errors[0]["message"] if field_errors else "Validation failed."
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation Error",
            "detail": summary_msg,
            "fields": field_errors,
        },
    )


app.include_router(api_router)
