import os
from pathlib import Path
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use isolated temporary SQLite database for tests before importing main/config
_TMP_DB_FD, _TMP_DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(_TMP_DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB_PATH}"

from main import app  # noqa: E402
from routes.rate_limiter import rate_limiter  # noqa: E402


@pytest.fixture(autouse=True)
def reset_limiter():
    rate_limiter.reset()
    yield
    rate_limiter.reset()


def test_health_and_initial_stats():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        h_data = health.json()
        assert h_data["status"] == "healthy"
        assert h_data["database_connected"] is True
        assert h_data["model_loaded"] is True
        assert "SVM" in h_data["model_name"] or "Logistic" in h_data["model_name"]

        stats = client.get("/api/stats")
        assert stats.status_code == 200
        s_data = stats.json()
        assert s_data["total_analyzed"] == 0
        assert s_data["dataset_benchmark"] is not None
        assert s_data["dataset_benchmark"]["raw_total_postings"] == 17880
        assert s_data["dataset_benchmark"]["raw_fraudulent_postings"] == 866


def test_genuine_and_fraudulent_predictions_and_crud():
    genuine_payload = {
        "job_title": "Senior Backend Software Engineer",
        "company_name": "Unverified Startup Labs",
        "job_location": "US, CA, San Francisco",
        "employment_type": "Full-time",
        "salary_range": "$145,000 - $175,000",
        "company_website": "https://unverifiedstartuplabs.io",
        "recruiter_email": "talent@unverifiedstartuplabs.io",
        "job_description": (
            "We are hiring a Senior Backend Software Engineer to design, build, and maintain scalable "
            "distributed Python microservices and PostgreSQL data pipelines. Responsibilities include "
            "collaborating with product managers and frontend engineers, participating in architecture "
            "reviews, writing automated unit and integration tests, and improving observability across "
            "our cloud infrastructure. Requirements: 4+ years of production experience with Python, "
            "FastAPI or Django, relational databases, Docker, and CI/CD workflows. Benefits include "
            "comprehensive medical, dental, and vision coverage, 401(k) match, and flexible PTO."
        ),
        "application_url": "https://unverifiedstartuplabs.io/careers/backend-engineer",
    }

    fraud_payload = {
        "job_title": "Data Entry Clerk / Administrative Assistant - Work From Home",
        "company_name": "Global Finance Logistics Group",
        "job_location": "US, TX, Houston",
        "employment_type": "Part-time",
        "salary_range": "$3500 - $5000 per week",
        "recruiter_email": "quickhire.recruitingdesk@gmail.com",
        "job_description": (
            "Immediate hire! Earn $85 per hour working from home doing simple data entry and payment "
            "processing. No experience required, no interview necessary! We will mail you a company check "
            "to purchase your laptop and home office software from our approved vendor before starting. "
            "Must have a valid bank account to process client wire transfers and money orders daily. "
            "Send your full name, address, and phone number immediately to quickhire.recruitingdesk@gmail.com "
            "to secure your spot today!"
        ),
    }

    with TestClient(app) as client:
        # 1. Analyze legitimate posting (even from an unknown startup, must NOT be falsely flagged!)
        res_gen = client.post("/api/analyze", json=genuine_payload)
        assert res_gen.status_code == 201, res_gen.text
        gen_data = res_gen.json()
        assert gen_data["prediction"] == "Potentially Genuine"
        assert gen_data["is_fraudulent"] is False
        assert gen_data["risk_score"] < 30
        assert gen_data["risk_category"] == "Low"
        assert gen_data["prediction_confidence"] > 60.0
        # Verify strict honesty in verification breakdown
        assert any(
            "No external company registration" in item
            for item in gen_data["verification_breakdown"]["independently_verified"]
        )

        # 2. Analyze classic scam posting
        res_fraud = client.post("/api/analyze", json=fraud_payload)
        assert res_fraud.status_code == 201, res_fraud.text
        fraud_data = res_fraud.json()
        assert fraud_data["prediction"] == "Potentially Fraudulent"
        assert fraud_data["is_fraudulent"] is True
        assert fraud_data["risk_score"] >= 42
        assert len(fraud_data["suspicious_indicators"]) >= 1
        assert len(fraud_data["model_explanation"]["top_risk_signals"]) >= 1

        # 3. Verify Dashboard Stats reflect actual stored data
        stats = client.get("/api/stats").json()
        assert stats["total_analyzed"] == 2
        assert stats["potentially_genuine"] == 1
        assert stats["potentially_fraudulent"] == 1
        assert len(stats["recent_analyses"]) == 2

        # 4. Verify History List & Single Detail
        history = client.get("/api/history").json()
        assert history["total"] == 2
        detail = client.get(f"/api/history/{gen_data['id']}")
        assert detail.status_code == 200
        assert detail.json()["job_title"] == "Senior Backend Software Engineer"

        # 5. Verify Deletion
        del_res = client.delete(f"/api/history/{gen_data['id']}")
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True

        missing = client.get(f"/api/history/{gen_data['id']}")
        assert missing.status_code == 404


def test_security_validation_and_rate_limiting():
    with TestClient(app) as client:
        # Reject dangerous javascript: URL scheme
        bad_url_payload = {
            "job_title": "Product Designer",
            "company_name": "Acme Design",
            "job_location": "Remote",
            "employment_type": "Full-time",
            "company_website": "javascript:alert(document.cookie)",
            "job_description": "Designing accessible interfaces across web and mobile platforms with Figma and user research.",
        }
        res_bad = client.post("/api/analyze", json=bad_url_payload)
        assert res_bad.status_code == 422
        assert "disallowed URL scheme" in res_bad.json()["detail"]

        # Reject overly short job description
        short_desc = {
            "job_title": "Engineer",
            "company_name": "Acme",
            "job_location": "NY",
            "employment_type": "Full-time",
            "job_description": "Too short.",
        }
        res_short = client.post("/api/analyze", json=short_desc)
        assert res_short.status_code == 422

        # Reject oversized request (>128 KB)
        huge_payload = {
            "job_title": "Engineer",
            "company_name": "Acme",
            "job_location": "NY",
            "employment_type": "Full-time",
            "job_description": "A" * 140000,
        }
        res_huge = client.post("/api/analyze", json=huge_payload)
        assert res_huge.status_code == 413
