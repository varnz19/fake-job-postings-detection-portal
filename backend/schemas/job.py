import re
from datetime import datetime
from typing import Dict, List, Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
HTML_SCRIPT_TAG_RE = re.compile(r"<\s*/?\s*(script|iframe|object|embed)[^>]*>", re.IGNORECASE)
EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
HOSTNAME_RE = re.compile(r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$")
FORBIDDEN_SCHEMES = {"javascript", "data", "file", "vbscript", "ftp", "blob", "about"}

ALLOWED_EMPLOYMENT_TYPES = {
    "Full-time",
    "Part-time",
    "Contract",
    "Temporary",
    "Internship",
    "Other",
    "Unspecified",
}


def sanitize_plain_text(value: str, preserve_newlines: bool = False) -> str:
    """Strip control characters, dangerous script tags, and excessive whitespace."""
    cleaned = CONTROL_CHARS_RE.sub("", value)
    cleaned = HTML_SCRIPT_TAG_RE.sub("", cleaned)
    if preserve_newlines:
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.splitlines()]
        cleaned = "\n".join(lines)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    else:
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def validate_safe_optional_url(raw_url: Optional[str], field_label: str) -> Optional[str]:
    """
    Validate and normalize a URL without ever opening or executing it.
    Only http:// and https:// schemes with valid domain names are permitted.
    """
    if raw_url is None:
        return None
    cleaned = sanitize_plain_text(raw_url)
    if not cleaned:
        return None

    if len(cleaned) > 500:
        raise ValueError(f"{field_label} must be 500 characters or fewer.")

    # Reject dangerous URI schemes immediately
    lower_val = cleaned.lower()
    if ":" in lower_val:
        scheme_candidate = lower_val.split(":", 1)[0].strip()
        if scheme_candidate in FORBIDDEN_SCHEMES:
            raise ValueError(f"{field_label} uses a disallowed URL scheme.")

    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", cleaned):
        cleaned = f"https://{cleaned}"

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError(f"{field_label} must start with http:// or https://.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or not HOSTNAME_RE.match(hostname):
        raise ValueError(f"{field_label} must contain a valid domain name (e.g., https://company.com).")

    return cleaned


class JobAnalyzeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    job_title: str = Field(..., min_length=2, max_length=200, description="Title of the job posting")
    company_name: str = Field(..., min_length=1, max_length=200, description="Hiring company or agency name")
    job_location: str = Field(..., min_length=2, max_length=200, description="City, region, country, or Remote")
    employment_type: str = Field(..., min_length=2, max_length=60, description="Employment arrangement")
    salary_range: Optional[str] = Field(default=None, max_length=120, description="Optional compensation range")
    company_website: Optional[str] = Field(default=None, max_length=500, description="Optional company website URL")
    recruiter_email: Optional[str] = Field(default=None, max_length=254, description="Optional recruiter contact email")
    job_description: str = Field(
        ...,
        min_length=30,
        max_length=25000,
        description="Full job description, requirements, and benefits text",
    )
    application_url: Optional[str] = Field(default=None, max_length=500, description="Optional application link")

    @field_validator("job_title")
    @classmethod
    def validate_job_title(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if len(cleaned) < 2:
            raise ValueError("Job title must contain at least 2 readable characters.")
        return cleaned

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if len(cleaned) < 1:
            raise ValueError("Company name is required.")
        return cleaned

    @field_validator("job_location")
    @classmethod
    def validate_job_location(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if len(cleaned) < 2:
            raise ValueError("Job location must contain at least 2 readable characters.")
        return cleaned

    @field_validator("employment_type")
    @classmethod
    def validate_employment_type(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        # Case-insensitive normalization to standard labels
        lookup = {item.lower(): item for item in ALLOWED_EMPLOYMENT_TYPES}
        normalized = lookup.get(cleaned.lower())
        if not normalized:
            allowed_list = ", ".join(sorted(ALLOWED_EMPLOYMENT_TYPES))
            raise ValueError(f"Employment type must be one of: {allowed_list}.")
        return normalized

    @field_validator("salary_range")
    @classmethod
    def validate_salary_range(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_plain_text(v)
        return cleaned or None

    @field_validator("company_website")
    @classmethod
    def validate_company_website(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_optional_url(v, "Company website")

    @field_validator("application_url")
    @classmethod
    def validate_application_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_optional_url(v, "Application URL")

    @field_validator("recruiter_email")
    @classmethod
    def validate_recruiter_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_plain_text(v).lower()
        if not cleaned:
            return None
        if len(cleaned) > 254 or not EMAIL_RE.match(cleaned):
            raise ValueError("Please enter a valid recruiter email address (e.g., hiring@company.com).")
        return cleaned

    @field_validator("job_description")
    @classmethod
    def validate_job_description(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v, preserve_newlines=True)
        if len(cleaned) < 30:
            raise ValueError("Job description must be at least 30 characters long for reliable analysis.")
        word_count = len(re.findall(r"[A-Za-z]{2,}", cleaned))
        if word_count < 6:
            raise ValueError("Job description must contain at least 6 meaningful words.")
        return cleaned


class FeatureContributionSchema(BaseModel):
    feature: str
    source_field: str
    direction: Literal["risk_increasing", "legitimacy_supporting"]
    contribution: float
    explanation: str


class SuspiciousIndicatorSchema(BaseModel):
    category: str
    severity: Literal["low", "moderate", "high"]
    title: str
    detail: str
    basis: Literal["ml_model_feature", "submission_context"]


class ModelExplanationSchema(BaseModel):
    summary: str
    model_name: str
    decision_threshold: float
    fraud_probability_percent: float
    confidence_explanation: str
    top_risk_signals: List[FeatureContributionSchema]
    top_legitimacy_signals: List[FeatureContributionSchema]
    methodology_note: str


class VerificationBreakdownSchema(BaseModel):
    model_based_findings: List[str]
    independently_verified: List[str]
    unverified_information: List[str]


class JobAnalysisResponse(BaseModel):
    id: int
    job_title: str
    company_name: str
    job_location: str
    employment_type: str
    salary_range: Optional[str] = None
    company_website: Optional[str] = None
    recruiter_email: Optional[str] = None
    application_url: Optional[str] = None
    job_description: str

    prediction: Literal["Potentially Genuine", "Potentially Fraudulent"]
    is_fraudulent: bool
    risk_score: int = Field(..., ge=0, le=100)
    fraud_probability: float = Field(..., ge=0.0, le=1.0)
    risk_category: Literal["Low", "Moderate", "High"]
    prediction_confidence: float = Field(..., ge=0.0, le=100.0)
    confidence_label: str

    suspicious_indicators: List[SuspiciousIndicatorSchema]
    model_explanation: ModelExplanationSchema
    verification_breakdown: VerificationBreakdownSchema
    safety_recommendations: List[str]
    disclaimer: str
    created_at: datetime


class HistorySummaryItem(BaseModel):
    id: int
    job_title: str
    company_name: str
    job_location: str
    employment_type: str
    prediction: str
    is_fraudulent: bool
    risk_score: int
    risk_category: str
    prediction_confidence: float
    created_at: datetime


class HistoryListResponse(BaseModel):
    total: int
    items: List[HistorySummaryItem]


class RiskDistributionSchema(BaseModel):
    low: int
    moderate: int
    high: int


class DatasetBenchmarkSchema(BaseModel):
    dataset_name: str
    raw_total_postings: int
    raw_fraudulent_postings: int
    raw_genuine_postings: int
    raw_fraud_rate_percent: float
    deduplicated_total_postings: int
    deduplicated_fraudulent_postings: int
    model_architecture: str
    test_roc_auc: float
    test_pr_auc: float
    fraud_precision: float
    fraud_recall: float
    fraud_f1: float
    false_positive_rate: float
    decision_threshold: float


class DashboardStatsResponse(BaseModel):
    total_analyzed: int
    potentially_fraudulent: int
    potentially_genuine: int
    average_risk_score: float
    risk_distribution: RiskDistributionSchema
    recent_analyses: List[HistorySummaryItem]
    dataset_benchmark: Optional[DatasetBenchmarkSchema] = None


class DeleteHistoryResponse(BaseModel):
    deleted: bool
    id: int
    message: str


class HealthResponse(BaseModel):
    status: str
    environment: str
    database_connected: bool
    model_loaded: bool
    model_name: Optional[str] = None
    trained_at: Optional[str] = None
