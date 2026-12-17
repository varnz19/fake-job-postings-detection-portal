from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text

from database.connection import Base


def _utc_now():
    return datetime.now(timezone.utc)


class JobAnalysis(Base):
    __tablename__ = "job_analyses"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Channel / input mode: 'email' | 'message' | 'link' | 'job_posting'
    source_type = Column(String(32), nullable=False, default="job_posting", index=True)

    # Submitted or inferred job details
    job_title = Column(String(255), nullable=False, index=True)
    company_name = Column(String(255), nullable=False, index=True)
    job_location = Column(String(255), nullable=False, default="Unspecified")
    employment_type = Column(String(100), nullable=False, default="Unspecified")
    salary_range = Column(String(150), nullable=True)
    company_website = Column(String(512), nullable=True)
    recruiter_email = Column(String(255), nullable=True)
    application_url = Column(String(512), nullable=True)
    job_description = Column(Text, nullable=False)

    # Prediction & scoring outputs
    prediction = Column(String(64), nullable=False, index=True)
    is_fraudulent = Column(Boolean, nullable=False, default=False, index=True)
    risk_score = Column(Integer, nullable=False, index=True)
    fraud_probability = Column(Float, nullable=False)
    risk_category = Column(String(32), nullable=False, index=True)
    prediction_confidence = Column(Float, nullable=False)
    confidence_label = Column(String(64), nullable=False)

    # Structured JSON payloads (stored as Text for seamless SQLite & MySQL compatibility)
    suspicious_indicators_json = Column(Text, nullable=False, default="[]")
    model_explanation_json = Column(Text, nullable=False, default="{}")
    verification_breakdown_json = Column(Text, nullable=False, default="{}")
    safety_recommendations_json = Column(Text, nullable=False, default="[]")

    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, index=True)
