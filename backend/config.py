import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_SQLITE_PATH = BASE_DIR / "database" / "jobshield.db"

APP_ENV = os.getenv("APP_ENV", "development")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH}")

# Comma-separated list of allowed frontend origins
_raw_origins = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
)
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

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
