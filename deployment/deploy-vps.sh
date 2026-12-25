#!/usr/bin/env bash
set -euo pipefail

# Idempotent Ubuntu / Hostinger KVM VPS deployment & update helper for JobShield.
# Usage: sudo bash deployment/deploy-vps.sh yourdomain.com

DOMAIN="${1:-yourdomain.com}"
APP_DIR="${APP_DIR:-/var/www/jobshield}"

echo "==> Installing system dependencies..."
apt-get update -y
apt-get install -y python3 python3-venv python3-pip nodejs npm nginx certbot python3-certbot-nginx

if [[ ! -d "$APP_DIR/backend" || ! -d "$APP_DIR/frontend" ]]; then
  echo "ERROR: Expected repository files under $APP_DIR"
  echo "Clone or copy the project into $APP_DIR first, then re-run this script."
  exit 1
fi

echo "==> Setting up Python backend virtual environment..."
cd "$APP_DIR/backend"
if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
fi
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt

if [[ ! -f ".env" ]]; then
  cp .env.example .env
  sed -i "s|yourdomain.com|$DOMAIN|g" .env
  echo "Created backend/.env — review CORS_ALLOWED_ORIGINS and DATABASE_URL."
fi

if [[ ! -f "ml/artifacts/jobshield_model.joblib" ]]; then
  echo "==> Trained model missing; running training pipeline..."
  ./.venv/bin/python ml/train_model.py
fi

echo "==> Initializing database schema..."
./.venv/bin/python init_db.py
mkdir -p "$APP_DIR/backend/database"
chown -R www-data:www-data "$APP_DIR/backend/database"

echo "==> Building React + Vite frontend..."
cd "$APP_DIR/frontend"
npm ci
VITE_API_BASE_URL="" npm run build

echo "==> Installing systemd service..."
cp "$APP_DIR/deployment/jobshield-backend.service" /etc/systemd/system/jobshield-backend.service
systemctl daemon-reload
systemctl enable jobshield-backend
systemctl restart jobshield-backend

echo "==> Configuring Nginx..."
cp "$APP_DIR/deployment/nginx-jobshield.conf" /etc/nginx/sites-available/jobshield
if [[ "$DOMAIN" != "yourdomain.com" ]]; then
  sed -i "s|yourdomain.com|$DOMAIN|g" /etc/nginx/sites-available/jobshield
fi
ln -sfn /etc/nginx/sites-available/jobshield /etc/nginx/sites-enabled/jobshield
nginx -t
systemctl reload nginx

echo ""
echo "Deployment complete!"
echo "Next step for HTTPS (if not already issued):"
echo "  sudo certbot --nginx -d $DOMAIN -d www.$DOMAIN --redirect"
echo "Health check:"
echo "  curl -sS http://127.0.0.1:8000/api/health"
