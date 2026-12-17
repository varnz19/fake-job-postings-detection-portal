import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, text
from sqlalchemy.orm import Session

from config import APP_ENV
from database.connection import get_db
from ml.predictor import STANDARD_DISCLAIMER, compute_instant_verdict, predictor
from models.analysis import JobAnalysis
from routes.rate_limiter import enforce_analyze_rate_limit, enforce_general_rate_limit
from schemas.job import (
    DashboardStatsResponse,
    DeleteHistoryResponse,
    HealthResponse,
    HistoryListResponse,
    HistorySummaryItem,
    JobAnalysisResponse,
    JobAnalyzeRequest,
    RiskDistributionSchema,
)

router = APIRouter(prefix="/api", tags=["JobShield API"])


def _row_to_full_response(row: JobAnalysis) -> JobAnalysisResponse:
    src = row.source_type if getattr(row, "source_type", None) in {"email", "message", "link", "job_posting"} else "job_posting"
    instant_verdict, verdict_headline = compute_instant_verdict(
        is_fraudulent=bool(row.is_fraudulent),
        risk_category=row.risk_category,
        risk_score=row.risk_score,
        source_type=src,
    )
    return JobAnalysisResponse(
        id=row.id,
        source_type=src,
        instant_verdict=instant_verdict,
        verdict_headline=verdict_headline,
        job_title=row.job_title,
        company_name=row.company_name,
        job_location=row.job_location,
        employment_type=row.employment_type,
        salary_range=row.salary_range,
        company_website=row.company_website,
        recruiter_email=row.recruiter_email,
        application_url=row.application_url,
        job_description=row.job_description,
        prediction=row.prediction,
        is_fraudulent=bool(row.is_fraudulent),
        risk_score=row.risk_score,
        fraud_probability=row.fraud_probability,
        risk_category=row.risk_category,
        prediction_confidence=row.prediction_confidence,
        confidence_label=row.confidence_label,
        suspicious_indicators=json.loads(row.suspicious_indicators_json or "[]"),
        model_explanation=json.loads(row.model_explanation_json or "{}"),
        verification_breakdown=json.loads(row.verification_breakdown_json or "{}"),
        safety_recommendations=json.loads(row.safety_recommendations_json or "[]"),
        disclaimer=STANDARD_DISCLAIMER,
        created_at=row.created_at,
    )


def _row_to_summary(row: JobAnalysis) -> HistorySummaryItem:
    src = getattr(row, "source_type", None) or "job_posting"
    return HistorySummaryItem(
        id=row.id,
        source_type=src,
        job_title=row.job_title,
        company_name=row.company_name,
        job_location=row.job_location,
        employment_type=row.employment_type,
        prediction=row.prediction,
        is_fraudulent=bool(row.is_fraudulent),
        risk_score=row.risk_score,
        risk_category=row.risk_category,
        prediction_confidence=row.prediction_confidence,
        created_at=row.created_at,
    )


@router.post(
    "/analyze",
    response_model=JobAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_analyze_rate_limit)],
)
def analyze_job_posting(
    payload: JobAnalyzeRequest,
    db: Session = Depends(get_db),
) -> JobAnalysisResponse:
    """Analyze a copied email, SMS/chat message, job link, or full job posting and store the result."""
    if not predictor.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Machine learning model is not loaded on the server.",
        )

    result = predictor.analyze(payload)

    record = JobAnalysis(
        source_type=result["source_type"],
        job_title=result["resolved_job_title"],
        company_name=result["resolved_company_name"],
        job_location=result["resolved_job_location"],
        employment_type=result["resolved_employment_type"],
        salary_range=payload.salary_range,
        company_website=payload.company_website,
        recruiter_email=result["resolved_recruiter_email"],
        application_url=result["resolved_application_url"],
        job_description=result["resolved_job_description"],
        prediction=result["prediction"],
        is_fraudulent=result["is_fraudulent"],
        risk_score=result["risk_score"],
        fraud_probability=result["fraud_probability"],
        risk_category=result["risk_category"],
        prediction_confidence=result["prediction_confidence"],
        confidence_label=result["confidence_label"],
        suspicious_indicators_json=json.dumps(result["suspicious_indicators"]),
        model_explanation_json=json.dumps(result["model_explanation"]),
        verification_breakdown_json=json.dumps(result["verification_breakdown"]),
        safety_recommendations_json=json.dumps(result["safety_recommendations"]),
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return _row_to_full_response(record)


@router.get(
    "/history",
    response_model=HistoryListResponse,
    dependencies=[Depends(enforce_general_rate_limit)],
)
def list_analysis_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    risk_category: Optional[str] = Query(default=None),
    source_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> HistoryListResponse:
    """Retrieve stored job analysis history ordered from most recent to oldest."""
    query = db.query(JobAnalysis)

    if risk_category and risk_category in {"Low", "Moderate", "High"}:
        query = query.filter(JobAnalysis.risk_category == risk_category)

    if source_type and source_type in {"email", "message", "link", "job_posting"}:
        query = query.filter(JobAnalysis.source_type == source_type)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (JobAnalysis.job_title.ilike(pattern)) | (JobAnalysis.company_name.ilike(pattern))
        )

    total = query.count()
    rows = query.order_by(JobAnalysis.created_at.desc(), JobAnalysis.id.desc()).offset(offset).limit(limit).all()

    return HistoryListResponse(
        total=total,
        items=[_row_to_summary(r) for r in rows],
    )


@router.get(
    "/history/{analysis_id}",
    response_model=JobAnalysisResponse,
    dependencies=[Depends(enforce_general_rate_limit)],
)
def get_analysis_detail(
    analysis_id: int,
    db: Session = Depends(get_db),
) -> JobAnalysisResponse:
    """Retrieve full details for a single stored job analysis."""
    row = db.query(JobAnalysis).filter(JobAnalysis.id == analysis_id).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis entry #{analysis_id} was not found.",
        )
    return _row_to_full_response(row)


@router.delete(
    "/history/{analysis_id}",
    response_model=DeleteHistoryResponse,
    dependencies=[Depends(enforce_general_rate_limit)],
)
def delete_analysis_entry(
    analysis_id: int,
    db: Session = Depends(get_db),
) -> DeleteHistoryResponse:
    """Delete a specific job analysis record from history."""
    row = db.query(JobAnalysis).filter(JobAnalysis.id == analysis_id).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis entry #{analysis_id} was not found.",
        )

    db.delete(row)
    db.commit()
    return DeleteHistoryResponse(
        deleted=True,
        id=analysis_id,
        message=f"Analysis entry #{analysis_id} has been permanently deleted.",
    )


@router.get(
    "/stats",
    response_model=DashboardStatsResponse,
    dependencies=[Depends(enforce_general_rate_limit)],
)
def get_dashboard_statistics(
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Return actual aggregated statistics from stored analyses plus genuine EMSCAD benchmark metadata."""
    agg = db.query(
        func.count(JobAnalysis.id).label("total"),
        func.sum(case((JobAnalysis.is_fraudulent.is_(True), 1), else_=0)).label("fraud_count"),
        func.sum(case((JobAnalysis.is_fraudulent.is_(False), 1), else_=0)).label("genuine_count"),
        func.avg(JobAnalysis.risk_score).label("avg_risk"),
        func.sum(case((JobAnalysis.risk_category == "Low", 1), else_=0)).label("low_count"),
        func.sum(case((JobAnalysis.risk_category == "Moderate", 1), else_=0)).label("mod_count"),
        func.sum(case((JobAnalysis.risk_category == "High", 1), else_=0)).label("high_count"),
    ).one()

    total = int(agg.total or 0)
    fraud_count = int(agg.fraud_count or 0)
    genuine_count = int(agg.genuine_count or 0)
    avg_risk = round(float(agg.avg_risk or 0.0), 1)

    recent_rows = (
        db.query(JobAnalysis)
        .order_by(JobAnalysis.created_at.desc(), JobAnalysis.id.desc())
        .limit(6)
        .all()
    )

    return DashboardStatsResponse(
        total_analyzed=total,
        potentially_fraudulent=fraud_count,
        potentially_genuine=genuine_count,
        average_risk_score=avg_risk,
        risk_distribution=RiskDistributionSchema(
            low=int(agg.low_count or 0),
            moderate=int(agg.mod_count or 0),
            high=int(agg.high_count or 0),
        ),
        recent_analyses=[_row_to_summary(r) for r in recent_rows],
        dataset_benchmark=predictor.get_dataset_benchmark(),
    )


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify database connectivity and ML model readiness."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    healthy = db_ok and predictor.is_loaded
    return HealthResponse(
        status="healthy" if healthy else "degraded",
        environment=APP_ENV,
        database_connected=db_ok,
        model_loaded=predictor.is_loaded,
        model_name=predictor.model_name,
        trained_at=predictor.trained_at,
    )
