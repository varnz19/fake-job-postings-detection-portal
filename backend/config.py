import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_SQLITE_PATH = BASE_DIR / "database" / "jobshield.db"


def _parse_bool(value: str, default: bool) -> bool:
    if value is None or not str(value).strip():
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("mysql://"):
        return "mysql+pymysql://" + url[len("mysql://"):]
    return url


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"

DATABASE_URL = _normalize_database_url(
    os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH}")
)

# Comma-separated list of allowed frontend origins
_raw_origins = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
)
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

# Deployment & Reverse Proxy Controls
ENABLE_API_DOCS = _parse_bool(os.getenv("ENABLE_API_DOCS"), default=not IS_PRODUCTION)
TRUST_PROXY_HEADERS = _parse_bool(os.getenv("TRUST_PROXY_HEADERS"), default=IS_PRODUCTION)
SERVE_FRONTEND = _parse_bool(os.getenv("SERVE_FRONTEND"), default=False)
FRONTEND_DIST_DIR = Path(
    os.getenv("FRONTEND_DIST_DIR", str(BASE_DIR.parent / "frontend" / "dist"))
)

# Security & Rate Limiting
MAX_REQUEST_SIZE_BYTES = int(os.getenv("MAX_REQUEST_SIZE_BYTES", str(128 * 1024)))  # 128 KB max payload
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "30"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
ANALYZE_RATE_LIMIT_REQUESTS = int(os.getenv("ANALYZE_RATE_LIMIT_REQUESTS", "15"))

# ML Artifact paths
MODEL_ARTIFACT_PATH = Path(
    os.getenv("MODEL_ARTIFACT_PATH", str(BASE_DIR / "ml" / "artifacts" / "jobshield_model.joblib"))
)
METRICS_ARTIFACT_PATH = Path(
    os.getenv("METRICS_ARTIFACT_PATH", str(BASE_DIR / "ml" / "artifacts" / "evaluation_metrics.json"))
)
