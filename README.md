# JobShield – AI-Powered Fake Job Posting Detection Platform

JobShield is a streamlined 2-page web application that helps job seekers instantly evaluate **Text / Chat messages**, **Recruitment Emails**, **Job Links / URLs**, and **Detailed Job Postings** for potential fraud risks.

Predictions combine a **Multi-Field TF-IDF + Platt-Calibrated Linear SVM** trained on the **Employment Scam Aegean Dataset (EMSCAD)** with channel-specific scam signals and URL/domain forensics (shorteners, high-abuse TLDs, brand impersonation, and SSRF-safe static page previews).

---

## 1. Architecture & Project Structure

```text
fake-job-postings-detection-portal/
├── Dockerfile                    # Multi-stage production build (Node + Python 3.11)
├── docker-compose.yml            # Single-command Docker Compose setup w/ volume
├── render.yaml                   # 1-click Render Blueprint deployment
├── .dockerignore
├── start.sh                      # Local dev launcher (starts backend + frontend)
├── backend/
│   ├── main.py                   # FastAPI entrypoint, CORS, security headers, optional SPA serving
│   ├── config.py                 # Env config (DB normalization, proxy trust, API docs, limits)
│   ├── init_db.py                # Database table initialization CLI script
│   ├── requirements.txt          # Pinned ML & API Python dependencies
│   ├── .env.example              # Backend environment variable template
│   ├── database/
│   │   └── connection.py         # SQLAlchemy engine & session (SQLite WAL + MySQL pooling)
│   ├── models/
│   │   └── analysis.py           # JobAnalysis ORM table definition
│   ├── schemas/
│   │   └── job.py                # Pydantic request sanitization, safe URL validation & schemas
│   ├── routes/
│   │   ├── api.py                # REST endpoints (/api/analyze, /history, /stats, /health)
│   │   └── rate_limiter.py       # Sliding-window IP rate limiter (proxy-aware + stale pruning)
│   ├── ml/
│   │   ├── preprocessing.py      # Token normalization & TextStructureExtractor transformer
│   │   ├── channel_analyzer.py   # Email, SMS/DM & URL domain forensics + SSRF-safe preview
│   │   ├── prepare_dataset.py    # EMSCAD loader, cleaner & pre-split deduplicator
│   │   ├── train_model.py        # Stratified CV comparison, training & joblib persistence
│   │   ├── predictor.py          # Inference engine & feature contribution explainability
│   │   └── artifacts/            # Saved jobshield_model.joblib (2.4 MB) & evaluation_metrics.json
│   └── tests/
│       └── test_api_and_ml.py    # Pytest API, ML, security, proxy limiter & SPA serving tests
├── frontend/
│   ├── package.json              # React 18 + Vite + Lucide React configuration
│   ├── vite.config.js            # Dev server /api proxy & production build settings
│   ├── vercel.json               # Vercel SPA rewrite & security headers
│   ├── .env.example              # Frontend environment variable template
│   ├── public/
│   │   └── .htaccess             # Apache SPA routing fallback for static hosting
│   └── src/
│       ├── App.jsx               # 2-page router (/ and /history, plus /results/:id report view)
│       ├── App.css               # Single unified dark-navy (#0A1E26) stylesheet
│       ├── assets/               # Custom JobShield vector shield mark
│       ├── components/           # Navbar, Footer, QuickScannerWidget, RiskGauge, RiskDistributionChart, StatusBadge
│       ├── pages/                # DetectJobPage (/), HistoryPage (/history), ResultPage (/results/:id)
│       └── services/
│           └── api.js            # Fetch client for FastAPI backend
├── deployment/
│   ├── deploy-vps.sh             # Idempotent Hostinger/Ubuntu VPS deploy script
│   ├── jobshield-backend.service # Systemd unit file for FastAPI
│   └── nginx-jobshield.conf      # HTTPS Nginx reverse-proxy & SPA configuration
└── MODEL_EVALUATION.md           # Detailed ML methodology, confusion matrix & limitations report
```

---

## 2. Local Development

### Quick Start (Both Servers)

```bash
./start.sh
```

- **Frontend:** http://127.0.0.1:5173
- **Backend API:** http://127.0.0.1:8000 (Health: `/api/health`, Docs: `/docs`)

### Manual Setup

```bash
# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python init_db.py
uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# Frontend (second terminal)
cd frontend
npm install
npm run dev
```

---

## 3. REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/analyze` | Analyze a `message`, `email`, `link`, or `job_posting`, persist to DB, and return instant verdict + explanation. |
| `GET` | `/api/history` | List stored analyses (`?limit=50&offset=0&risk_category=High&source_type=message&search=query`). |
| `GET` | `/api/history/{id}` | Retrieve full prediction report and feature attributions for a specific analysis. |
| `DELETE` | `/api/history/{id}` | Permanently delete a stored analysis record. |
| `GET` | `/api/stats` | Return actual aggregated counts, risk distribution, recent analyses, and EMSCAD benchmark metadata. |
| `GET` | `/api/health` | Check live database connectivity and ML model readiness. |

---

## 4. Deployment Options

The trained model (`backend/ml/artifacts/jobshield_model.joblib`, ~2.4 MB) is committed to the repository so **no retraining is required during deployment**. Raw training data (`backend/ml/data/*.csv`) is excluded via `.gitignore` and `.dockerignore`.

### Option A: Docker / Docker Compose (Recommended — Single Container)

Runs both the compiled React frontend and the FastAPI + ML backend in one hardened non-root container with a persistent SQLite volume:

```bash
docker compose up --build -d
```

Open http://localhost:8000. Check health with:

```bash
curl -sS http://localhost:8000/api/health
```

Set `CORS_ALLOWED_ORIGINS=https://yourdomain.com` and optionally `DATABASE_URL=mysql+pymysql://...` when deploying behind a public HTTPS reverse proxy.

### Option B: Render (1-Click Blueprint)

1. Push this repository to GitHub/GitLab.
2. In Render, choose **New → Blueprint** and select the repo (`render.yaml` is pre-configured).
3. Set `CORS_ALLOWED_ORIGINS` to your Render HTTPS URL (e.g., `https://jobshield.onrender.com`).
4. Render builds the `Dockerfile`, runs health checks on `/api/health`, and serves both UI and API over HTTPS.

> Note: Render free-tier containers have an ephemeral filesystem, so SQLite history resets on redeploys/restarts unless you attach a persistent disk or point `DATABASE_URL` to a managed database.

### Option C: Hostinger KVM VPS (Ubuntu + systemd + Nginx + HTTPS)

1. Copy or clone this repository into `/var/www/jobshield`.
2. Run the automated idempotent deploy script:
   ```bash
   sudo bash /var/www/jobshield/deployment/deploy-vps.sh yourdomain.com
   ```
3. Review `/var/www/jobshield/backend/.env` (set `CORS_ALLOWED_ORIGINS` and optional MySQL `DATABASE_URL`).
4. Enable Let's Encrypt HTTPS:
   ```bash
   sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com --redirect
   ```

### Option D: Split Hosting (Vercel / Static Web Host + External Python API)

- **Frontend (Vercel):** Set project root directory to `frontend`, build command `npm run build`, output directory `dist`, and env var `VITE_API_BASE_URL=https://api.yourdomain.com`. `frontend/vercel.json` handles SPA rewrites and security headers.
- **Frontend (Hostinger Shared/Apache):** Run `VITE_API_BASE_URL=https://api.yourdomain.com npm run build` and upload `frontend/dist/` (includes `public/.htaccess`).
- **Backend:** Host `backend/` via Docker, Render, or VPS and set `SERVE_FRONTEND=false` and `CORS_ALLOWED_ORIGINS=https://yourdomain.com`.

---

## 5. Database Configuration & MySQL Migration

Default storage uses SQLite (WAL mode) and auto-creates its parent directory if missing.

To migrate to **MySQL** (`mysql://` URLs are automatically normalized to `mysql+pymysql://`):

```sql
CREATE DATABASE jobshield_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'jobshield_user'@'localhost' IDENTIFIED BY 'STRONG_PASSWORD_HERE';
GRANT ALL PRIVILEGES ON jobshield_db.* TO 'jobshield_user'@'localhost';
FLUSH PRIVILEGES;
```

Set in `backend/.env`:

```env
DATABASE_URL=mysql+pymysql://jobshield_user:STRONG_PASSWORD_HERE@127.0.0.1:3306/jobshield_db
```

Then run `python init_db.py`.

---

## 6. Testing & Verification

```bash
# Backend API, ML, security, proxy rate-limiter & SPA fallback tests
backend/.venv/bin/pytest backend/tests/test_api_and_ml.py -v

# Frontend production build check
cd frontend && npm run build
```

See [`MODEL_EVALUATION.md`](./MODEL_EVALUATION.md) for full EMSCAD model evaluation metrics and known limitations.

---

## 7. Production Security Defaults

- **Pinned ML Runtime:** `scikit-learn==1.6.1`, `numpy==2.0.2`, `scipy==1.13.1`, and `joblib==1.5.3` prevent deserialization mismatches across Python environments.
- **API Docs Disabled in Production:** `ENABLE_API_DOCS` defaults to `false` when `APP_ENV=production`.
- **Safe Error Handling:** Unhandled exceptions are logged server-side and return generic JSON `500` responses without leaking stack traces.
- **Proxy-Aware Rate Limiting:** When `TRUST_PROXY_HEADERS=true` (default in production), per-IP sliding-window limits read valid `X-Forwarded-For` / `X-Real-IP` headers and periodically prune stale buckets.
- **Payload & Header Hardening:** `128 KB` body limit (`413`), SSRF-protected static link previews, path-traversal-safe SPA serving, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `Permissions-Policy`.
