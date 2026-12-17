import re
from datetime import datetime
from typing import List, Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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

SourceTypeLiteral = Literal["email", "message", "link", "job_posting"]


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
    Validate and normalize a URL to http:// or https:// with a valid domain name.
    Rejects javascript:, data:, file:, and other dangerous schemes.
    """
    if raw_url is None:
        return None
    cleaned = sanitize_plain_text(raw_url)
    if not cleaned:
        return None

    if len(cleaned) > 500:
        raise ValueError(f"{field_label} must be 500 characters or fewer.")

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
        raise ValueError(f"{field_label} must contain a valid domain name (e.g., https://company.com/job).")

    return cleaned


class JobAnalyzeRequest(BaseModel):
    """
    Unified request supporting BOTH:
    1. Instant single-paste checks: source_type in ('email', 'message', 'link') with raw_text or target_url.
    2. Detailed job form submissions: source_type == 'job_posting' with structured fields.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    source_type: SourceTypeLiteral = Field(
        default="job_posting",
        description="Channel being analyzed: 'email', 'message', 'link', or 'job_posting'",
    )

    # Instant mode fields
    raw_text: Optional[str] = Field(
        default=None,
        max_length=25000,
        description="Copied email body, SMS/WhatsApp/chat message, or pasted job text",
    )
    target_url: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Copied job link or application URL when source_type='link'",
    )

    # Structured fields (optional in instant modes, required in job_posting mode)
    job_title: Optional[str] = Field(default=None, max_length=200)
    company_name: Optional[str] = Field(default=None, max_length=200)
    job_location: Optional[str] = Field(default=None, max_length=200)
    employment_type: Optional[str] = Field(default="Unspecified", max_length=60)
    salary_range: Optional[str] = Field(default=None, max_length=120)
    company_website: Optional[str] = Field(default=None, max_length=500)
    recruiter_email: Optional[str] = Field(default=None, max_length=254)
    job_description: Optional[str] = Field(default=None, max_length=25000)
    application_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("job_title", "company_name", "job_location", "salary_range")
    @classmethod
    def clean_short_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_plain_text(v)
        return cleaned or None

    @field_validator("employment_type")
    @classmethod
    def validate_employment_type(cls, v: Optional[str]) -> str:
        if v is None or not v.strip():
            return "Unspecified"
        cleaned = sanitize_plain_text(v)
        lookup = {item.lower(): item for item in ALLOWED_EMPLOYMENT_TYPES}
        normalized = lookup.get(cleaned.lower())
        if not normalized:
            allowed_list = ", ".join(sorted(ALLOWED_EMPLOYMENT_TYPES))
            raise ValueError(f"Employment type must be one of: {allowed_list}.")
        return normalized

    @field_validator("company_website")
    @classmethod
    def validate_company_website(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_optional_url(v, "Company website")

    @field_validator("application_url")
    @classmethod
    def validate_application_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_optional_url(v, "Application URL")

    @field_validator("target_url")
    @classmethod
    def validate_target_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_optional_url(v, "Copied link")

    @field_validator("recruiter_email")
    @classmethod
    def validate_recruiter_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_plain_text(v).lower()
        if not cleaned:
            return None
        if len(cleaned) > 254 or not EMAIL_RE.match(cleaned):
            raise ValueError("Please enter a valid sender/recruiter email address (e.g., hiring@company.com).")
        return cleaned

    @field_validator("raw_text", "job_description")
    @classmethod
    def clean_multiline_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_plain_text(v, preserve_newlines=True)
        return cleaned or None

    @model_validator(mode="after")
    def check_mode_requirements(self) -> "JobAnalyzeRequest":
        if self.source_type == "link":
            link = self.target_url or self.application_url or self.company_website
            if not link:
                raise ValueError("Please paste a valid job link (e.g., https://company.com/jobs/123).")
            self.target_url = link
            return self

        if self.source_type in {"email", "message"}:
            body = self.raw_text or self.job_description
            if not body or len(body) < 12:
                label = "email" if self.source_type == "email" else "text message"
                raise ValueError(f"Please paste the {label} content (at least 12 characters).")
            self.raw_text = body
            return self

        # Default structured job_posting mode
        if not self.job_title or len(self.job_title) < 2:
            raise ValueError("Job title must contain at least 2 readable characters.")
        if not self.company_name or len(self.company_name) < 1:
            raise ValueError("Company name is required.")
        if not self.job_location or len(self.job_location) < 2:
            raise ValueError("Job location must contain at least 2 readable characters.")

        desc = self.job_description or self.raw_text
        if not desc or len(desc) < 30:
            raise ValueError("Job description must be at least 30 characters long for reliable analysis.")
        word_count = len(re.findall(r"[A-Za-z]{2,}", desc))
        if word_count < 6:
            raise ValueError("Job description must contain at least 6 meaningful words.")
        self.job_description = desc
        return self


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
    link_fetch_note: Optional[str] = None


class VerificationBreakdownSchema(BaseModel):
    model_based_findings: List[str]
    independently_verified: List[str]
    unverified_information: List[str]


class JobAnalysisResponse(BaseModel):
    id: int
    source_type: SourceTypeLiteral
    instant_verdict: str
    verdict_headline: str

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
    source_type: str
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
