import json
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

import joblib
import numpy as np
import pandas as pd
from scipy import sparse

from config import METRICS_ARTIFACT_PATH, MODEL_ARTIFACT_PATH
from ml.channel_analyzer import (
    FREE_WEBMAIL_DOMAINS,
    evaluate_channel_signals,
    infer_title_and_company,
    safe_fetch_job_link_text,
)
from ml.preprocessing import clean_job_text, normalize_employment_type
from schemas.job import JobAnalyzeRequest

STRUCTURE_FEATURE_LABELS = {
    "desc_char_len_log": "Job description character length profile",
    "desc_word_count_log": "Job description word count depth",
    "uppercase_ratio": "Uppercase capitalization density",
    "exclamation_density": "Exclamation mark frequency",
    "digit_ratio": "Numeric character density",
    "currency_mention_count": "Currency and pay mentions in description",
    "has_salary_range": "Structured salary range field provided",
    "embedded_url_count": "External links embedded inside description",
    "embedded_email_count": "Direct email addresses inside description",
    "embedded_phone_count": "Direct phone numbers inside description",
}

STANDARD_DISCLAIMER = (
    "Disclaimer: JobShield predictions are probabilistic statistical estimates combining a machine "
    "learning model trained on the Employment Scam Aegean Dataset (EMSCAD) with channel and link "
    "risk signals. Results are not definitive proof of fraud or legitimacy, and JobShield does not "
    "independently verify employers. Always verify independently before sharing personal data."
)


def _extract_root_domain(hostname: str) -> str:
    host = (hostname or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host


def _replace_special_tokens(term: str) -> str:
    replaced = term.replace("urltoken", "[external link]")
    replaced = replaced.replace("emailtoken", "[email address]")
    replaced = replaced.replace("phonetoken", "[phone number]")
    return replaced


def _humanize_feature_name(raw_feature: str) -> tuple[str, str, str]:
    if raw_feature.startswith("title_tfidf__"):
        term = _replace_special_tokens(raw_feature.split("__", 1)[1])
        return f'Title term: "{term}"', "Title / Subject", term

    if raw_feature.startswith("body_tfidf__"):
        term = _replace_special_tokens(raw_feature.split("__", 1)[1])
        return f'Text phrase: "{term}"', "Content Text", term

    if raw_feature.startswith("location_tfidf__"):
        term = raw_feature.split("__", 1)[1]
        return f'Location token: "{term.upper()}"', "Location", term

    if raw_feature.startswith("employment_ohe__"):
        val = raw_feature.split("employment_type_norm_", 1)[-1]
        return f"Employment type: {val}", "Employment Type", val

    if raw_feature.startswith("structure_num__"):
        key = raw_feature.split("__", 1)[1]
        label = STRUCTURE_FEATURE_LABELS.get(key, key.replace("_", " ").capitalize())
        return label, "Text Structure", label

    return raw_feature, "Posting", raw_feature


def compute_instant_verdict(is_fraudulent: bool, risk_category: str, risk_score: int, source_type: str) -> tuple[str, str]:
    """Return (instant_verdict, verdict_headline) for immediate plain-English clarity."""
    noun_map = {
        "email": "recruitment email",
        "message": "message",
        "link": "job link",
        "job_posting": "job posting",
    }
    noun = noun_map.get(source_type, "submission")

    if is_fraudulent or risk_category == "High":
        if risk_score >= 65:
            return (
                "HIGH RISK — Likely Fake / Scam",
                f"Stop: This {noun} shows strong fraud patterns ({risk_score}/100 risk). Do not reply, click untrusted links, or send personal details.",
            )
        return (
            "FLAGGED — Potentially Fake",
            f"Warning: This {noun} crossed the fraud detection threshold ({risk_score}/100 risk). Verify on the company's official website before engaging.",
        )

    if risk_category == "Moderate":
        return (
            "CAUTION — Suspicious Signals Found",
            f"Proceed carefully: This {noun} scored {risk_score}/100 (Moderate Risk). Confirm the recruiter and official careers page independently.",
        )

    return (
        "LOW RISK — Appears Legitimate",
        f"No major scam patterns detected in this {noun} ({risk_score}/100 risk). Still confirm the official company domain before sharing sensitive documents.",
    )


class JobShieldPredictor:
    def __init__(
        self,
        model_path: Path = MODEL_ARTIFACT_PATH,
        metrics_path: Path = METRICS_ARTIFACT_PATH,
    ) -> None:
        self.model_path = model_path
        self.metrics_path = metrics_path
        self.bundle: Optional[dict] = None
        self.metrics_report: Optional[dict] = None

    def load(self) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Trained ML model artifact not found at {self.model_path}. "
                "Run `python backend/ml/train_model.py` first."
            )
        self.bundle = joblib.load(self.model_path)
        if self.metrics_path.exists():
            with open(self.metrics_path, "r", encoding="utf-8") as f:
                self.metrics_report = json.load(f)

    @property
    def is_loaded(self) -> bool:
        return self.bundle is not None

    @property
    def model_name(self) -> Optional[str]:
        return self.bundle.get("model_name") if self.bundle else None

    @property
    def trained_at(self) -> Optional[str]:
        return self.bundle.get("trained_at") if self.bundle else None

    def get_dataset_benchmark(self) -> Optional[dict]:
        if not self.metrics_report:
            return None
        ds = self.metrics_report.get("dataset", {})
        tm = self.metrics_report.get("held_out_test_metrics", {})
        fraud_cls = tm.get("fraud_class", {})
        return {
            "dataset_name": ds.get("dataset_name", "Employment Scam Aegean Dataset (EMSCAD)"),
            "raw_total_postings": ds.get("raw_total_postings", 17880),
            "raw_fraudulent_postings": ds.get("raw_fraudulent_postings", 866),
            "raw_genuine_postings": ds.get("raw_genuine_postings", 17014),
            "raw_fraud_rate_percent": ds.get("raw_fraud_rate_percent", 4.84),
            "deduplicated_total_postings": ds.get("deduplicated_total_postings", 0),
            "deduplicated_fraudulent_postings": ds.get("deduplicated_fraudulent_postings", 0),
            "model_architecture": self.metrics_report.get("selected_model", "Calibrated Linear SVM"),
            "test_roc_auc": tm.get("roc_auc", 0.0),
            "test_pr_auc": tm.get("pr_auc", 0.0),
            "fraud_precision": fraud_cls.get("precision", 0.0),
            "fraud_recall": fraud_cls.get("recall", 0.0),
            "fraud_f1": fraud_cls.get("f1_score", 0.0),
            "false_positive_rate": tm.get("false_positive_rate", 0.0),
            "decision_threshold": self.metrics_report.get("decision_threshold", 0.415),
        }

    def analyze(self, payload: JobAnalyzeRequest) -> dict:
        if not self.bundle:
            self.load()
        assert self.bundle is not None

        pipeline = self.bundle["pipeline"]
        threshold = float(self.bundle["decision_threshold"])
        feature_names: List[str] = self.bundle["feature_names"]
        averaged_coef: np.ndarray = self.bundle["averaged_coef"]
        model_name: str = self.bundle["model_name"]

        source_type = payload.source_type
        link_fetch_note: Optional[str] = None
        fetched_title: Optional[str] = None
        text_for_analysis = payload.job_description or payload.raw_text or ""
        primary_url = payload.target_url or payload.application_url

        # 1. If source_type == 'link', safely inspect the URL and attempt SSRF-safe static text extraction
        if source_type == "link" and primary_url:
            fetch_info = safe_fetch_job_link_text(primary_url)
            link_fetch_note = fetch_info.get("reason")
            fetched_title = fetch_info.get("title")
            if fetch_info.get("fetched") and fetch_info.get("body"):
                if text_for_analysis:
                    text_for_analysis = f"{fetch_info['body']}\n\n{text_for_analysis}"
                else:
                    text_for_analysis = fetch_info["body"]

        parsed_host = None
        if primary_url:
            parsed_host = _extract_root_domain(urlparse(primary_url).hostname or "")

        resolved_title, resolved_company = infer_title_and_company(
            source_type=source_type,
            raw_text=text_for_analysis,
            explicit_title=payload.job_title,
            explicit_company=payload.company_name,
            fetched_title=fetched_title,
            url_hostname=parsed_host,
        )
        resolved_location = payload.job_location or "Unspecified"
        resolved_emp_type = payload.employment_type or "Unspecified"

        # 2. Evaluate channel & link forensics (Email, SMS/WhatsApp/Telegram, URL phishing/shorteners)
        channel_eval = evaluate_channel_signals(
            source_type=source_type,
            raw_content=text_for_analysis,
            sender_email=payload.recruiter_email,
            target_url=primary_url,
        )
        channel_boost = float(channel_eval["risk_boost"])
        channel_indicators = list(channel_eval["indicators"])

        resolved_email = payload.recruiter_email or (
            channel_eval["extracted_emails"][0] if channel_eval["extracted_emails"] else None
        )
        resolved_app_url = primary_url or (
            channel_eval["extracted_urls"][0] if channel_eval["extracted_urls"] else None
        )

        # 3. Run trained EMSCAD ML model whenever meaningful text is available
        has_sufficient_text = len(text_for_analysis.strip()) >= 18
        top_risk_signals: List[dict] = []
        top_legitimacy_signals: List[dict] = []

        if has_sufficient_text:
            input_df = pd.DataFrame(
                [
                    {
                        "clean_title": clean_job_text(resolved_title),
                        "clean_body": clean_job_text(text_for_analysis),
                        "clean_location": clean_job_text(resolved_location),
                        "employment_type_norm": normalize_employment_type(resolved_emp_type),
                        "salary_range": payload.salary_range or "",
                        "raw_body": text_for_analysis,
                    }
                ]
            )
            ml_prob = float(pipeline.predict_proba(input_df)[0, 1])
            ml_prob = max(0.0, min(1.0, ml_prob))

            # Short SMS/chat messages or brief emails are naturally much shorter than 400-word
            # job-board listings; prevent length-based false alarms when no channel red flags exist.
            word_count = len(text_for_analysis.split())
            if source_type in {"message", "email"} and word_count < 90:
                brevity_scale = min(1.0, 0.32 + 0.68 * (word_count / 90.0))
                effective_ml_prob = ml_prob * brevity_scale
            else:
                effective_ml_prob = ml_prob

            # Probabilistic noisy-OR fusion: preserves low ML score when channel_boost == 0,
            # while elevating score when either EMSCAD ML or channel/URL scam rules trigger.
            fraud_prob = 1.0 - (1.0 - effective_ml_prob) * (1.0 - channel_boost)

            preprocessor = pipeline.named_steps["preprocessor"]
            transformed = preprocessor.transform(input_df)
            x_row = transformed.toarray().ravel() if sparse.issparse(transformed) else np.asarray(transformed).ravel()
            contributions = x_row * averaged_coef

            pos_indices = np.where((contributions > 0.025) & (np.abs(x_row) > 1e-6))[0]
            pos_sorted = pos_indices[np.argsort(contributions[pos_indices])[::-1]]
            for idx in pos_sorted[:6]:
                raw_feat = feature_names[idx]
                if (
                    raw_feat.startswith("structure_num__")
                    and x_row[idx] < 0
                    and "len_log" not in raw_feat
                    and "word_count" not in raw_feat
                ):
                    continue
                label, source_field, phrase = _humanize_feature_name(raw_feat)
                top_risk_signals.append(
                    {
                        "feature": label,
                        "source_field": source_field,
                        "direction": "risk_increasing",
                        "contribution": round(float(contributions[idx]), 4),
                        "explanation": _describe_feature_impact(raw_feat, phrase, is_risk=True),
                    }
                )

            neg_indices = np.where((contributions < -0.025) & (np.abs(x_row) > 1e-6))[0]
            neg_sorted = neg_indices[np.argsort(contributions[neg_indices])]
            for idx in neg_sorted[:6]:
                raw_feat = feature_names[idx]
                label, source_field, phrase = _humanize_feature_name(raw_feat)
                top_legitimacy_signals.append(
                    {
                        "feature": label,
                        "source_field": source_field,
                        "direction": "legitimacy_supporting",
                        "contribution": round(float(abs(contributions[idx])), 4),
                        "explanation": _describe_feature_impact(raw_feat, phrase, is_risk=False),
                    }
                )
        else:
            # URL-only fallback when remote job page blocked static text preview and user provided no text
            url_meta = channel_eval.get("primary_url_meta") or {}
            base_domain_prior = 0.08 if url_meta.get("is_known_platform") else 0.16
            fraud_prob = 1.0 - (1.0 - base_domain_prior) * (1.0 - channel_boost)

        fraud_prob = max(0.0, min(1.0, fraud_prob))
        risk_score = int(round(fraud_prob * 100))
        is_fraudulent = fraud_prob >= threshold
        prediction = "Potentially Fraudulent" if is_fraudulent else "Potentially Genuine"

        low_cutoff = min(0.25, threshold * 0.72)
        high_cutoff = max(0.60, threshold + 0.20)
        if fraud_prob < low_cutoff:
            risk_category = "Low"
        elif fraud_prob < high_cutoff:
            risk_category = "Moderate"
        else:
            risk_category = "High"

        if is_fraudulent:
            margin_ratio = (fraud_prob - threshold) / max(1.0 - threshold, 1e-6)
        else:
            margin_ratio = (threshold - fraud_prob) / max(threshold, 1e-6)
        margin_ratio = max(0.0, min(1.0, margin_ratio))
        prediction_confidence = round(50.0 + 48.5 * (margin_ratio ** 0.75), 1)
        if not has_sufficient_text:
            # Cap confidence lower when only URL domain structure could be inspected without job text
            prediction_confidence = min(prediction_confidence, 74.0)

        if prediction_confidence >= 85.0:
            confidence_label = "High Statistical Margin"
        elif prediction_confidence >= 68.0:
            confidence_label = "Moderate Statistical Margin"
        else:
            confidence_label = "Borderline (Near Decision Threshold)"

        instant_verdict, verdict_headline = compute_instant_verdict(
            is_fraudulent=is_fraudulent,
            risk_category=risk_category,
            risk_score=risk_score,
            source_type=source_type,
        )

        suspicious_indicators = self._merge_suspicious_indicators(
            payload=payload,
            source_type=source_type,
            top_risk_signals=top_risk_signals,
            channel_indicators=channel_indicators,
            fraud_prob=fraud_prob,
            threshold=threshold,
            resolved_email=resolved_email,
            text_for_analysis=text_for_analysis,
        )

        threshold_pct = round(threshold * 100, 1)
        prob_pct = round(fraud_prob * 100, 1)

        confidence_explanation = (
            f"Fraud Risk Score ({risk_score}/100) estimates scam likelihood ({prob_pct}% combined probability). "
            f"Prediction Confidence ({prediction_confidence}%) measures how far this score stands from the "
            f"{threshold_pct}% fraud threshold—not a guarantee of correctness."
        )

        summary = self._build_explanation_summary(
            source_type=source_type,
            has_sufficient_text=has_sufficient_text,
            prediction=prediction,
            risk_score=risk_score,
            risk_category=risk_category,
            prob_pct=prob_pct,
            threshold_pct=threshold_pct,
            top_risk_signals=top_risk_signals,
            top_legitimacy_signals=top_legitimacy_signals,
            channel_indicators=channel_indicators,
            link_fetch_note=link_fetch_note,
        )

        model_explanation = {
            "summary": summary,
            "model_name": model_name,
            "decision_threshold": threshold,
            "fraud_probability_percent": prob_pct,
            "confidence_explanation": confidence_explanation,
            "top_risk_signals": top_risk_signals,
            "top_legitimacy_signals": top_legitimacy_signals,
            "methodology_note": (
                "Combines EMSCAD TF-IDF + Calibrated Linear SVM feature weights with channel-specific "
                "email, messaging, and URL domain forensics."
            ),
            "link_fetch_note": link_fetch_note,
        }

        verification_breakdown = self._build_verification_breakdown(
            source_type=source_type,
            resolved_company=resolved_company,
            resolved_email=resolved_email,
            company_website=payload.company_website,
            application_url=resolved_app_url,
            salary_range=payload.salary_range,
            prediction=prediction,
            prob_pct=prob_pct,
            threshold_pct=threshold_pct,
            has_sufficient_text=has_sufficient_text,
            link_fetch_note=link_fetch_note,
            top_risk_signals=top_risk_signals,
        )

        safety_recommendations = self._build_safety_recommendations(
            source_type=source_type,
            resolved_company=resolved_company,
            risk_category=risk_category,
            is_fraudulent=is_fraudulent,
            suspicious_indicators=suspicious_indicators,
            application_url=resolved_app_url,
            has_sufficient_text=has_sufficient_text,
        )

        stored_description = text_for_analysis.strip() if text_for_analysis.strip() else f"Submitted URL: {primary_url}"

        return {
            "source_type": source_type,
            "instant_verdict": instant_verdict,
            "verdict_headline": verdict_headline,
            "resolved_job_title": resolved_title,
            "resolved_company_name": resolved_company,
            "resolved_job_location": resolved_location,
            "resolved_employment_type": resolved_emp_type,
            "resolved_recruiter_email": resolved_email,
            "resolved_application_url": resolved_app_url,
            "resolved_job_description": stored_description,
            "prediction": prediction,
            "is_fraudulent": is_fraudulent,
            "risk_score": risk_score,
            "fraud_probability": round(fraud_prob, 4),
            "risk_category": risk_category,
            "prediction_confidence": prediction_confidence,
            "confidence_label": confidence_label,
            "suspicious_indicators": suspicious_indicators,
            "model_explanation": model_explanation,
            "verification_breakdown": verification_breakdown,
            "safety_recommendations": safety_recommendations,
            "disclaimer": STANDARD_DISCLAIMER,
        }

    def _merge_suspicious_indicators(
        self,
        payload: JobAnalyzeRequest,
        source_type: str,
        top_risk_signals: List[dict],
        channel_indicators: List[dict],
        fraud_prob: float,
        threshold: float,
        resolved_email: Optional[str],
        text_for_analysis: str,
    ) -> List[dict]:
        indicators: List[dict] = list(channel_indicators)

        strong_ml_signals = [s for s in top_risk_signals if s["contribution"] >= 0.08]
        for sig in strong_ml_signals[:4]:
            sev = (
                "high"
                if (sig["contribution"] >= 0.22 and fraud_prob >= threshold * 0.75)
                else ("moderate" if sig["contribution"] >= 0.13 else "low")
            )
            indicators.append(
                {
                    "category": f"ML Text Signal ({sig['source_field']})",
                    "severity": sev,
                    "title": sig["feature"],
                    "detail": sig["explanation"],
                    "basis": "ml_model_feature",
                }
            )

        # Domain mismatch check when both company_website and recruiter_email are available
        if payload.company_website and resolved_email and "@" in resolved_email:
            email_domain = resolved_email.split("@", 1)[1].lower().strip()
            website_domain = _extract_root_domain(urlparse(payload.company_website).hostname or "")
            if (
                website_domain
                and email_domain not in FREE_WEBMAIL_DOMAINS
                and email_domain != website_domain
                and not email_domain.endswith(f".{website_domain}")
            ):
                indicators.append(
                    {
                        "category": "Domain Consistency Signal",
                        "severity": "moderate",
                        "title": "Sender Email Domain Differs from Company Website",
                        "detail": (
                            f"Email domain ({email_domain}) does not match the company website "
                            f"({website_domain}). Confirm whether an external agency is authorized."
                        ),
                        "basis": "submission_context",
                    }
                )

        if source_type == "job_posting" and text_for_analysis:
            word_count = len(text_for_analysis.split())
            if word_count < 55:
                indicators.append(
                    {
                        "category": "Posting Completeness Context",
                        "severity": "low" if fraud_prob < threshold else "moderate",
                        "title": f"Brief job description ({word_count} words)",
                        "detail": "Short job descriptions omit verifiable technical specifics and carry higher uncertainty.",
                        "basis": "submission_context",
                    }
                )

        return indicators

    def _build_explanation_summary(
        self,
        source_type: str,
        has_sufficient_text: bool,
        prediction: str,
        risk_score: int,
        risk_category: str,
        prob_pct: float,
        threshold_pct: float,
        top_risk_signals: List[dict],
        top_legitimacy_signals: List[dict],
        channel_indicators: List[dict],
        link_fetch_note: Optional[str],
    ) -> str:
        if source_type == "link" and not has_sufficient_text:
            base = (
                f"URL & domain forensics scored this link at {risk_score}/100 ({risk_category} risk; "
                f"{threshold_pct}% fraud threshold)."
            )
            if link_fetch_note:
                return f"{base} {link_fetch_note}"
            return base

        if prediction == "Potentially Fraudulent":
            lead = (
                f"Classified as Potentially Fraudulent with a {risk_score}/100 risk score "
                f"({prob_pct}% combined fraud probability vs. {threshold_pct}% threshold)."
            )
            reasons = [c["title"] for c in channel_indicators[:2]] + [s["feature"] for s in top_risk_signals[:2]]
            if reasons:
                return f"{lead} Primary red flags: {', '.join(reasons[:3])}."
            return lead

        lead = (
            f"Classified as Potentially Genuine with a {risk_score}/100 risk score "
            f"({prob_pct}% fraud probability, below the {threshold_pct}% threshold; {risk_category} risk)."
        )
        if top_legitimacy_signals:
            terms = ", ".join(s["feature"] for s in top_legitimacy_signals[:3])
            return f"{lead} Legitimacy-supporting language includes {terms}."
        return lead

    def _build_verification_breakdown(
        self,
        source_type: str,
        resolved_company: str,
        resolved_email: Optional[str],
        company_website: Optional[str],
        application_url: Optional[str],
        salary_range: Optional[str],
        prediction: str,
        prob_pct: float,
        threshold_pct: float,
        has_sufficient_text: bool,
        link_fetch_note: Optional[str],
        top_risk_signals: List[dict],
    ) -> Dict[str, List[str]]:
        model_findings = [
            f"Overall classification: {prediction} ({prob_pct}% risk probability vs. {threshold_pct}% threshold).",
        ]
        if has_sufficient_text:
            model_findings.append(
                f"Evaluated {source_type.replace('_', ' ')} text through the EMSCAD TF-IDF + Calibrated Linear SVM pipeline ({len(top_risk_signals)} elevated ML text signals)."
            )
        if link_fetch_note:
            model_findings.append(f"Link inspection status: {link_fetch_note}")

        independently_verified = [
            "No external company registration, business license, or recruiter identity has been verified. JobShield analyzes text and URL structure without authenticating employer ownership."
        ]

        unverified_items = [
            f'Sender / employer authorization: Whether the sender genuinely represents "{resolved_company}" could not be verified.',
        ]
        if resolved_email:
            unverified_items.append(
                f"Email ownership: Corporate authorization of {resolved_email} has not been externally authenticated."
            )
        if application_url or company_website:
            target = application_url or company_website
            unverified_items.append(
                f"Destination portal ownership: Domain ownership and form safety of {target} must be verified independently."
            )
        if salary_range:
            unverified_items.append(
                f'Stated pay ("{salary_range}") has not been confirmed with the hiring organization.'
            )

        return {
            "model_based_findings": model_findings,
            "independently_verified": independently_verified,
            "unverified_information": unverified_items,
        }

    def _build_safety_recommendations(
        self,
        source_type: str,
        resolved_company: str,
        risk_category: str,
        is_fraudulent: bool,
        suspicious_indicators: List[dict],
        application_url: Optional[str],
        has_sufficient_text: bool,
    ) -> List[str]:
        recs: List[str] = []

        if source_type == "message":
            recs.append(
                "Treat unsolicited SMS, WhatsApp, or Telegram job offers with high skepticism—legitimate recruiters rarely cold-text phone numbers promising daily payouts."
            )
        elif source_type == "email":
            recs.append(
                "Check the full sender email header (not just the display name) and never reply with ID scans, banking details, or upfront fees."
            )
        elif source_type == "link" and not has_sufficient_text:
            recs.append(
                "Because the remote page required sign-in or blocked static preview, copy and paste the visible job text into the Email or Text tab for a full ML language check."
            )

        if is_fraudulent or risk_category in {"High", "Moderate"}:
            recs.append(
                f'Search for the official website of "{resolved_company}" independently in your browser instead of clicking links inside the message.'
            )
            recs.append(
                "Never deposit employer checks to buy equipment, never pay training/application fees, and never transfer money or crypto to unlock tasks."
            )
        else:
            recs.append(
                "Confirm the listing appears on the company's official careers domain and insist on a verifiable live interview before sharing sensitive personal documents."
            )

        if application_url:
            recs.append(
                "Verify the exact domain spelling of the link for subtle typosquatting or extra hyphens before entering credentials."
            )

        return recs


def _describe_feature_impact(raw_feat: str, phrase: str, is_risk: bool) -> str:
    if raw_feat.startswith("title_tfidf__"):
        if is_risk:
            return f'The title/subject phrase "{phrase}" appeared disproportionately in fraudulent EMSCAD ads.'
        return f'The title phrase "{phrase}" aligns with legitimate professional roles in EMSCAD.'

    if raw_feat.startswith("body_tfidf__"):
        if is_risk:
            return f'The text phrase "{phrase}" carries positive fraud weight in the trained TF-IDF model.'
        return f'The term "{phrase}" is statistically associated with genuine job specifications.'

    if raw_feat.startswith("location_tfidf__"):
        if is_risk:
            return f'Location token "{phrase.upper()}" showed higher relative fraud incidence in training data.'
        return f'Location specificity ("{phrase.upper()}") supports posting legitimacy.'

    if raw_feat.startswith("employment_ohe__"):
        if is_risk:
            return f'"{phrase}" roles showed a slightly higher conditional scam rate when paired with other text signals.'
        return f'"{phrase}" matches structured employment listings in the training corpus.'

    if raw_feat.startswith("structure_num__"):
        if "len_log" in raw_feat or "word_count" in raw_feat:
            if is_risk:
                return "Shorter or less detailed text contributed toward higher risk compared with full job specs."
            return "Detailed posting length contributed toward lower fraud risk."
        if is_risk:
            return f"{phrase} shifted toward patterns observed in fraudulent training postings."
        return f"{phrase} matched baseline structural norms of genuine postings."

    return f'Feature "{phrase}" influenced the linear classifier score.'


predictor = JobShieldPredictor()
