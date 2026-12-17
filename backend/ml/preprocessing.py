import html
import math
import re
from typing import Iterable, List

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

EMSCAD_URL_TOKEN_RE = re.compile(r"#URL_[0-9a-fA-F]+#")
EMSCAD_EMAIL_TOKEN_RE = re.compile(r"#EMAIL_[0-9a-fA-F]+#")
EMSCAD_PHONE_TOKEN_RE = re.compile(r"#PHONE_[0-9a-fA-F]+#")

LIVE_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
LIVE_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
LIVE_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b")
CURRENCY_RE = re.compile(r"[$£€¥]|\b(?:usd|eur|gbp|cad|aud)\b", re.IGNORECASE)
WORD_RE = re.compile(r"\b\w+\b")

STANDARD_EMPLOYMENT_TYPES = {
    "full-time": "Full-time",
    "part-time": "Part-time",
    "contract": "Contract",
    "temporary": "Temporary",
    "other": "Other",
    "internship": "Other",  # EMSCAD encodes internships under employment_type='Other' or required_experience='Internship'
    "unspecified": "Unspecified",
}


def normalize_employment_type(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return "Unspecified"
    return STANDARD_EMPLOYMENT_TYPES.get(value.strip().lower(), "Other")


def clean_job_text(value: object) -> str:
    """
    Normalize both EMSCAD masked tokens (#URL_<sha256>#, #EMAIL_<sha256>#, #PHONE_<sha256>#)
    and live user-submitted URLs, emails, and phone numbers into unified tokens.
    This prevents hash memorization during training and eliminates train-serve skew.
    """
    if not isinstance(value, str) or not value:
        return ""

    text = html.unescape(value)
    text = EMSCAD_URL_TOKEN_RE.sub(" urltoken ", text)
    text = EMSCAD_EMAIL_TOKEN_RE.sub(" emailtoken ", text)
    text = EMSCAD_PHONE_TOKEN_RE.sub(" phonetoken ", text)

    text = LIVE_URL_RE.sub(" urltoken ", text)
    text = LIVE_EMAIL_RE.sub(" emailtoken ", text)
    text = LIVE_PHONE_RE.sub(" phonetoken ", text)

    # Remove residual HTML tags if present
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def count_contact_tokens(raw_text: object) -> tuple[int, int, int]:
    if not isinstance(raw_text, str) or not raw_text:
        return 0, 0, 0
    urls = len(EMSCAD_URL_TOKEN_RE.findall(raw_text)) + len(LIVE_URL_RE.findall(raw_text))
    emails = len(EMSCAD_EMAIL_TOKEN_RE.findall(raw_text)) + len(LIVE_EMAIL_RE.findall(raw_text))
    phones = len(EMSCAD_PHONE_TOKEN_RE.findall(raw_text)) + len(LIVE_PHONE_RE.findall(raw_text))
    return urls, emails, phones


class TextStructureExtractor(BaseEstimator, TransformerMixin):
    """
    Leakage-free structural feature transformer operating per-sample on raw job text and metadata.
    Fitted inside the scikit-learn Pipeline so StandardScaler statistics come strictly from training data.
    """

    FEATURE_NAMES: List[str] = [
        "desc_char_len_log",
        "desc_word_count_log",
        "uppercase_ratio",
        "exclamation_density",
        "digit_ratio",
        "currency_mention_count",
        "has_salary_range",
        "embedded_url_count",
        "embedded_email_count",
        "embedded_phone_count",
    ]

    def fit(self, X: pd.DataFrame, y: object = None) -> "TextStructureExtractor":
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        rows = []
        for _, row in X.iterrows():
            raw_body = row.get("raw_body", "") or ""
            if not isinstance(raw_body, str):
                raw_body = ""
            unmasked = html.unescape(raw_body)
            # Strip long SHA-256 hex tokens before measuring character/digit/uppercase ratios
            measured_text = EMSCAD_URL_TOKEN_RE.sub(" URL ", unmasked)
            measured_text = EMSCAD_EMAIL_TOKEN_RE.sub(" EMAIL ", measured_text)
            measured_text = EMSCAD_PHONE_TOKEN_RE.sub(" PHONE ", measured_text)

            char_len = len(measured_text)
            words = WORD_RE.findall(measured_text)
            word_count = len(words)

            alpha_chars = [c for c in measured_text if c.isalpha()]
            alpha_count = len(alpha_chars)
            upper_count = sum(1 for c in alpha_chars if c.isupper())
            uppercase_ratio = (upper_count / alpha_count) if alpha_count > 0 else 0.0

            exclamations = measured_text.count("!")
            exclamation_density = (exclamations / max(word_count, 1)) * 100.0

            digit_count = sum(1 for c in measured_text if c.isdigit())
            digit_ratio = (digit_count / char_len) if char_len > 0 else 0.0

            currency_mentions = min(len(CURRENCY_RE.findall(measured_text)), 10)

            salary_val = row.get("salary_range", None)
            has_salary = 1.0 if (isinstance(salary_val, str) and salary_val.strip()) else 0.0

            urls, emails, phones = count_contact_tokens(raw_body)

            rows.append(
                [
                    math.log1p(char_len),
                    math.log1p(word_count),
                    uppercase_ratio,
                    min(exclamation_density, 25.0),
                    digit_ratio,
                    float(currency_mentions),
                    has_salary,
                    float(min(urls, 10)),
                    float(min(emails, 10)),
                    float(min(phones, 10)),
                ]
            )

        return np.asarray(rows, dtype=np.float64)

    def get_feature_names_out(self, input_features: Iterable[str] = None) -> np.ndarray:
        return np.asarray(self.FEATURE_NAMES, dtype=object)
