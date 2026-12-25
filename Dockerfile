# ==============================================================================
# Stage 1: Build React + Vite frontend bundle
# ==============================================================================
FROM node:22-alpine AS frontend-builder

WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
# Empty base URL ensures same-origin /api requests routed to FastAPI
ENV VITE_API_BASE_URL=""
RUN npm run build

# ==============================================================================
# Stage 2: Production FastAPI + Scikit-learn runtime serving API and SPA
# ==============================================================================
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    ENABLE_API_DOCS=false \
    TRUST_PROXY_HEADERS=true \
    SERVE_FRONTEND=true \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    DATABASE_URL=sqlite:////app/data/jobshield.db \
    PORT=8000

WORKDIR /app/backend

# Install pinned backend & ML dependencies first for better Docker layer caching
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend source & trained ML artifacts (exclude raw CSV via .dockerignore)
COPY backend/ ./

# Copy compiled frontend build from Stage 1
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

# Create non-root runtime user and writable persistent data directory
RUN useradd --create-home --shell /usr/sbin/nologin appuser && \
    mkdir -p /app/data && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.getenv('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=4)" || exit 1

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
