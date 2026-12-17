# JobShield – AI-Powered Fake Job Posting Detection Platform

JobShield is a full-stack web application that helps job seekers evaluate employment postings for potential fraud risks using a machine learning pipeline trained on the **Employment Scam Aegean Dataset (EMSCAD)**.

Rather than relying on static keyword rules or fabricated authenticity claims, JobShield scores job postings with a **Multi-Field TF-IDF + Platt-Calibrated Linear SVM** pipeline, provides per-feature linear explanations, and strictly separates statistical ML findings from unverified employer details.

---

## 1. Architecture & Project Structure

```text
fake-job-postings-detection-portal/
├── backend/
│   ├── main.py                 # FastAPI entrypoint, CORS, payload size & security headers
│   ├── config.py               # Environment-driven configuration (SQLite / MySQL / limits)
│   ├── init_db.py              # Database table initialization CLI script
│   ├── requirements.txt        # Python dependencies
│   ├── .env.example            # Backend environment variable template
│   ├── database/
│   │   └── connection.py       # SQLAlchemy engine & session (SQLite WAL + MySQL pooling)
│   ├── models/
│   │   └── analysis.py         # JobAnalysis ORM table definition
│   ├── schemas/
│   │   └── job.py              # Pydantic request sanitization, safe URL validation & schemas
│   ├── routes/
│   │   ├── api.py              # REST endpoints (/api/analyze, /history, /stats, /health)
│   │   └── rate_limiter.py     # Thread-safe sliding-window IP rate limiter
│   ├── ml/
│   │   ├── preprocessing.py    # Token normalization & TextStructureExtractor transformer
│   │   ├── prepare_dataset.py  # EMSCAD loader, cleaner & pre-split deduplicator
│   │   ├── train_model.py      # Stratified CV comparison, training & joblib persistence
│   │   ├── predictor.py        # Inference engine & feature contribution explainability
│   │   └── artifacts/          # Saved jobshield_model.joblib & evaluation_metrics.json
│   └── tests/
│       └── test_api_and_ml.py  # Pytest unit & integration test suite
├── frontend/
│   ├── package.json            # React 18 + Vite + Lucide React configuration
│   ├── vite.config.js          # Dev server /api proxy & production build settings
│   ├── .env.example            # Frontend environment variable template
│   ├── public/
│   │   └── .htaccess           # Apache SPA routing fallback for Hostinger Web Hosting
│   └── src/
│       ├── App.jsx             # Client router & layout shell
│       ├── App.css             # Single unified cybersecurity dark-navy (#0A1E26) stylesheet
│       ├── assets/             # Custom JobShield vector shield mark
│       ├── components/         # Navbar, Footer, RiskGauge, RiskDistributionChart, StatusBadge
│       ├── pages/              # Landing, DetectJob, Result, Dashboard, History, AboutSafety
│       └── services/
│           └── api.js          # Fetch client for FastAPI backend
├── deployment/
│   ├── jobshield-backend.service # Systemd unit file for Hostinger VPS
│   └── nginx-jobshield.conf      # HTTPS Nginx reverse-proxy & SPA configuration
└── MODEL_EVALUATION.md         # Detailed ML methodology, confusion matrix & limitations report
```

---

## 2. Local Development Setup

### Prerequisites
- **Python** 3.9+
- **Node.js** 18+ and **npm** 9+

### Step 1: Backend & Machine Learning Setup

```bash
cd backend

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Optional: copy environment configuration
cp .env.example .env
# For local development, keep CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# (Optional) Re-prepare EMSCAD dataset and retrain the ML model
# A trained artifact is already generated in backend/ml/artifacts/jobshield_model.joblib
python ml/prepare_dataset.py
python ml/train_model.py

# Initialize the SQLite database tables
python init_db.py

# Start the FastAPI server on port 8000
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Step 2: Frontend Setup

Open a second terminal:

```bash
cd frontend

# Install npm packages
npm install

# Start Vite development server (proxies /api -> http://127.0.0.1:8000)
npm run dev
```

Open `http://localhost:5173` in your browser.

### Step 3: Production Frontend Build

```bash
cd frontend
npm run build
```

This outputs optimized static assets into `frontend/dist/`.

---

## 3. REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/analyze` | Validate and score a job posting with the trained ML pipeline, persist to DB, and return full risk report. |
| `GET` | `/api/history` | List stored analyses (`?limit=50&offset=0&risk_category=High&search=engineer`). |
| `GET` | `/api/history/{id}` | Retrieve full prediction report and feature attributions for a specific analysis. |
| `DELETE` | `/api/history/{id}` | Permanently delete a stored analysis record. |
| `GET` | `/api/stats` | Return actual aggregated counts, risk distribution, recent analyses, and EMSCAD benchmark metadata. |
| `GET` | `/api/health` | Check live database connectivity and ML model readiness. |

---

## 4. Database Initialization & Migrating from SQLite to MySQL

By default, JobShield uses a zero-configuration SQLite database (`backend/database/jobshield.db`) in WAL mode.

To migrate to **MySQL** (e.g., Hostinger MySQL or managed cloud MySQL):

1. Create a UTF-8 MySQL database and user:
   ```sql
   CREATE DATABASE jobshield_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'jobshield_user'@'localhost' IDENTIFIED BY 'STRONG_PASSWORD_HERE';
   GRANT ALL PRIVILEGES ON jobshield_db.* TO 'jobshield_user'@'localhost';
   FLUSH PRIVILEGES;
   ```
2. Update `DATABASE_URL` in `backend/.env` (`pymysql` driver is already included in `requirements.txt`):
   ```env
   DATABASE_URL=mysql+pymysql://jobshield_user:STRONG_PASSWORD_HERE@127.0.0.1:3306/jobshield_db
   ```
3. Initialize the schema on MySQL:
   ```bash
   cd backend
   ./.venv/bin/python init_db.py
   ```

---

## 5. Testing Instructions

Run the automated backend & ML test suite (verifies health check, genuine startup posting classification, fraudulent scam posting classification, verification honesty boundaries, CRUD persistence, dangerous URL scheme blocking, oversized payload protection, and validation errors):

```bash
backend/.venv/bin/pytest backend/tests/test_api_and_ml.py -v
```

Verify the frontend production bundle compiles cleanly:

```bash
cd frontend && npm run build
```

See [`MODEL_EVALUATION.md`](./MODEL_EVALUATION.md) for the complete ML evaluation metrics (`0.9916` ROC-AUC, `0.9339` PR-AUC, `90.62%` fraud precision, `85.29%` fraud recall, `0.45%` false-positive rate on 3,488 held-out deduplicated postings).

---

## 6. Deploying on Hostinger

> **Important Hostinger Plan Compatibility Note:**  
> Standard Hostinger **Shared Web Hosting** and **Node.js Web Hosting** plans are designed for static/PHP or Node.js workloads and generally **do not support persistent ASGI Python daemons (FastAPI/Uvicorn + scikit-learn)**. Verify your exact Hostinger plan before deployment:
> - **Recommended (All-in-One):** Deploy both the React production build and the FastAPI Python service on a **Hostinger KVM VPS** (Ubuntu 22.04/24.04) behind Nginx with Let's Encrypt HTTPS.
> - **Alternative (Split Hosting):** Host the static `frontend/dist/` bundle (including `frontend/public/.htaccess`) on Hostinger Shared/Web Hosting (`https://yourdomain.com`), and host the independent `backend/` FastAPI service on a Hostinger VPS (`https://api.yourdomain.com`), setting `VITE_API_BASE_URL=https://api.yourdomain.com` at build time and `CORS_ALLOWED_ORIGINS=https://yourdomain.com` on the backend.

### Hostinger VPS Deployment Steps (Ubuntu + Nginx + Systemd + HTTPS)

1. **Provision Server Packages:**
   ```bash
   sudo apt update && sudo apt install -y python3 python3-venv python3-pip nodejs npm nginx certbot python3-certbot-nginx git
   ```
2. **Clone Project & Set Up Backend:**
   ```bash
   sudo mkdir -p /var/www/jobshield
   sudo chown -R $USER:$USER /var/www/jobshield
   git clone <your-repo-url> /var/www/jobshield

   cd /var/www/jobshield/backend
   python3 -m venv .venv
   ./.venv/bin/pip install --upgrade pip
   ./.venv/bin/pip install -r requirements.txt
   cp .env.example .env
   # Edit .env: set APP_ENV=production, CORS_ALLOWED_ORIGINS=https://yourdomain.com, and DATABASE_URL
   ./.venv/bin/python ml/train_model.py   # if jobshield_model.joblib is not already copied
   ./.venv/bin/python init_db.py
   ```
3. **Build Frontend for Production:**
   ```bash
   cd /var/www/jobshield/frontend
   cp .env.example .env
   # Leave VITE_API_BASE_URL empty when Nginx proxies /api on the same domain,
   # or set VITE_API_BASE_URL=https://api.yourdomain.com if deployed on separate subdomains.
   npm ci
   npm run build
   ```
4. **Enable Systemd Service for FastAPI:**
   ```bash
   sudo chown -R www-data:www-data /var/www/jobshield/backend/database
   sudo cp /var/www/jobshield/deployment/jobshield-backend.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now jobshield-backend
   sudo systemctl status jobshield-backend
   ```
5. **Configure Nginx & Enable HTTPS (TLS):**
   ```bash
   sudo cp /var/www/jobshield/deployment/nginx-jobshield.conf /etc/nginx/sites-available/jobshield
   # Replace yourdomain.com inside /etc/nginx/sites-available/jobshield with your actual domain
   sudo ln -s /etc/nginx/sites-available/jobshield /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx

   # Obtain and enforce Let's Encrypt HTTPS certificates
   sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com --redirect
   ```

---

## 7. Security & Responsible AI Practices

- **No Execution of Untrusted Links:** Submitted `company_website` and `application_url` values are validated strictly for safe `http://` or `https://` syntax (`javascript:`, `data:`, `file:` schemes are rejected) and are never fetched or opened by the server.
- **Payload & Rate Protections:** Requests exceeding `128 KB` return `413 Payload Too Large`; sliding-window per-IP rate limiting guards `/api/analyze` (`429 Too Many Requests`).
- **Restricted CORS & Security Headers:** `CORSMiddleware` restricts origins via `CORS_ALLOWED_ORIGINS`, accompanied by `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy`.
- **Probabilistic Honesty:** Predictions carry explicit probabilistic disclaimers, distinguish model findings from unverified employer details, and never claim external corporate verification occurred when none did.
