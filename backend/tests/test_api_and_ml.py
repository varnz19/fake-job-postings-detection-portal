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


def test_instant_email_message_and_link_modes():
    with TestClient(app) as client:
        # 1. Scam SMS / WhatsApp text message (single raw_text paste!)
        scam_msg = client.post(
            "/api/analyze",
            json={
                "source_type": "message",
                "raw_text": (
                    "Hi! I'm a recruiter from Indeed. Earn $300-$800 per day doing product rating "
                    "paid daily in USDT. Must be 23 years old. Contact us on WhatsApp https://wa.me/15550192831"
                ),
            },
        )
        assert scam_msg.status_code == 201, scam_msg.text
        sm_data = scam_msg.json()
        assert sm_data["source_type"] == "message"
        assert sm_data["is_fraudulent"] is True
        assert sm_data["risk_score"] >= 65
        assert "Fake" in sm_data["instant_verdict"] or "Scam" in sm_data["instant_verdict"]

        # 2. Genuine follow-up recruiter text message
        gen_msg = client.post(
            "/api/analyze",
            json={
                "source_type": "message",
                "raw_text": (
                    "Hi Jordan, this is Sam from Meridian Health Systems talent acquisition following up "
                    "on your Clinical Data Analyst application. Are you free Thursday at 2pm EST for a phone screen?"
                ),
            },
        )
        assert gen_msg.status_code == 201, gen_msg.text
        gm_data = gen_msg.json()
        assert gm_data["is_fraudulent"] is False
        assert gm_data["risk_score"] < 35

        # 3. Scam recruitment email (single paste + free webmail sender)
        scam_email = client.post(
            "/api/analyze",
            json={
                "source_type": "email",
                "recruiter_email": "onboarding.hr.desk@gmail.com",
                "raw_text": (
                    "Subject: Immediate Job Offer - Remote Data Entry ($75/hr)\n"
                    "Congratulations! No interview is required. Our accounting team will send you a certified "
                    "company check to purchase your MacBook Pro from our approved vendor before starting."
                ),
            },
        )
        assert scam_email.status_code == 201, scam_email.text
        se_data = scam_email.json()
        assert se_data["source_type"] == "email"
        assert se_data["is_fraudulent"] is True
        assert se_data["risk_score"] >= 60

        # 4. Spoofed brand phishing link (.xyz + http + brand impersonation)
        scam_link = client.post(
            "/api/analyze",
            json={
                "source_type": "link",
                "target_url": "http://amazon-remote-hiring-bonus.xyz/apply-now",
            },
        )
        assert scam_link.status_code == 201, scam_link.text
        sl_data = scam_link.json()
        assert sl_data["source_type"] == "link"
        assert sl_data["is_fraudulent"] is True
        assert sl_data["risk_score"] >= 60
        assert any("amazon" in ind["title"].lower() or ".xyz" in ind["title"].lower() for ind in sl_data["suspicious_indicators"])


def test_proxy_aware_rate_limiter_and_security_headers(monkeypatch):
    import config
    from routes.rate_limiter import _client_ip

    class _DummyClient:
        host = "127.0.0.1"

    class _DummyRequest:
        def __init__(self, headers):
            self.headers = headers
            self.client = _DummyClient()

    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", False)
    assert _client_ip(_DummyRequest({"x-forwarded-for": "203.0.113.10, 10.0.0.1"})) == "127.0.0.1"

    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    assert _client_ip(_DummyRequest({"x-forwarded-for": "203.0.113.10, 10.0.0.1"})) == "203.0.113.10"
    assert _client_ip(_DummyRequest({"x-real-ip": "198.51.100.7"})) == "198.51.100.7"
    assert _client_ip(_DummyRequest({"x-forwarded-for": "not-an-ip"})) == "127.0.0.1"

    # Confirm distinct forwarded IPs have independent rate-limit buckets when trusted
    monkeypatch.setattr(config, "RATE_LIMIT_REQUESTS", 1)
    with TestClient(app) as client:
        r1 = client.get("/api/stats", headers={"X-Forwarded-For": "203.0.113.20"})
        assert r1.status_code == 200
        assert r1.headers.get("permissions-policy") == "geolocation=(), microphone=(), camera=()"
        r2 = client.get("/api/stats", headers={"X-Forwarded-For": "203.0.113.20"})
        assert r2.status_code == 429
        r3 = client.get("/api/stats", headers={"X-Forwarded-For": "203.0.113.21"})
        assert r3.status_code == 200


def test_spa_frontend_serving_and_api_404_isolation():
    from fastapi import FastAPI
    from main import mount_frontend_if_available

    dist_dir = BACKEND_DIR.parent / "frontend" / "dist"
    assert (dist_dir / "index.html").is_file(), "Run `cd frontend && npm run build` before testing SPA serving."

    spa_app = FastAPI()
    mounted = mount_frontend_if_available(spa_app, dist_dir)
    assert mounted is True

    with TestClient(spa_app) as client:
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "JobShield" in root_res.text

        history_res = client.get("/history")
        assert history_res.status_code == 200
        assert "JobShield" in history_res.text

        api_missing = client.get("/api/nonexistent")
        assert api_missing.status_code == 404
        assert api_missing.json()["error"] == "Not Found"

        # Path traversal attempt must never serve files outside dist_dir
        traversal = client.get("/..%2F..%2Fetc%2Fpasswd")
        assert "root:" not in traversal.text
