from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import sys

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import (  # noqa: E402
    CORS_ALLOWED_ORIGINS,
    ENABLE_API_DOCS,
    FRONTEND_DIST_DIR,
    MAX_REQUEST_SIZE_BYTES,
    SERVE_FRONTEND,
)
from database.connection import init_db  # noqa: E402
from ml.predictor import predictor  # noqa: E402
from routes.api import router as api_router  # noqa: E402

logger = logging.getLogger("jobshield")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    predictor.load()
    yield


def mount_frontend_if_available(target_app: FastAPI, dist_dir: Path) -> bool:
    """
    Mount the compiled React/Vite SPA bundle onto a FastAPI instance for
    single-container production deployments (Docker, Render, etc.).
    Explicitly preserves 404 JSON responses for unknown /api/* paths and
    prevents directory traversal outside dist_dir.
    """
    index_file = dist_dir / "index.html"
    if not index_file.is_file():
        logger.warning("SERVE_FRONTEND is enabled, but %s was not found.", index_file)
        return False

    dist_resolved = dist_dir.resolve()
    assets_dir = dist_resolved / "assets"
    if assets_dir.is_dir():
        target_app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @target_app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "Not Found", "detail": "API endpoint not found."},
            )

        if full_path:
            candidate = (dist_resolved / full_path).resolve()
            if (
                str(candidate).startswith(str(dist_resolved) + os.sep)
                and candidate.is_file()
            ):
                return FileResponse(str(candidate))

        return FileResponse(str(dist_resolved / "index.html"))

    return True


app = FastAPI(
    title="JobShield API",
    description="AI-Powered Fake Job Posting Detection REST API trained on EMSCAD.",
    version="1.0.0",
    docs_url="/docs" if ENABLE_API_DOCS else None,
    redoc_url="/redoc" if ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_API_DOCS else None,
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
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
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


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error while processing %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "detail": "An unexpected server error occurred. Please try again later.",
        },
    )


app.include_router(api_router)

if SERVE_FRONTEND:
    mount_frontend_if_available(app, FRONTEND_DIST_DIR)
