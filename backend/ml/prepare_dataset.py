from pathlib import Path
from typing import Tuple
import urllib.request

import pandas as pd

from ml.preprocessing import clean_job_text, normalize_employment_type

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_DATASET_PATH = DATA_DIR / "fake_job_postings.csv"
EMSCAD_FALLBACK_URL = (
    "https://raw.githubusercontent.com/abbylmm/fake_job_posting/main/data/fake_job_postings.csv"
)

REQUIRED_COLUMNS = {
    "title",
    "location",
    "salary_range",
    "company_profile",
    "description",
    "requirements",
    "benefits",
    "employment_type",
    "fraudulent",
}


def ensure_dataset_exists(dataset_path: Path = DEFAULT_DATASET_PATH) -> Path:
    """Verify EMSCAD CSV exists locally, downloading it if missing."""
    dataset_path.parent.mkdir(parents=True, exist_ok=True)
    if not dataset_path.exists():
        print(f"[Dataset] Downloading EMSCAD dataset to {dataset_path} ...")
        urllib.request.urlretrieve(EMSCAD_FALLBACK_URL, dataset_path)
    return dataset_path


def load_and_prepare_emscad(dataset_path: Path = DEFAULT_DATASET_PATH) -> Tuple[pd.DataFrame, dict]:
    """
    Load the Employment Scam Aegean Dataset (EMSCAD), validate schema, handle missing values,
    normalize text fields to match live user submissions, and deduplicate exact duplicate postings
    prior to train/test splitting to eliminate data leakage.
    """
    path = ensure_dataset_exists(dataset_path)
    raw_df = pd.read_csv(path)

    missing_cols = REQUIRED_COLUMNS - set(raw_df.columns)
    if missing_cols:
        raise ValueError(f"Dataset is missing required EMSCAD columns: {sorted(missing_cols)}")

    raw_total = int(len(raw_df))
    raw_fraud = int(raw_df["fraudulent"].sum())
    raw_genuine = raw_total - raw_fraud

    df = raw_df.copy()

    # Handle missing values consistently with live user form submissions
    df["title"] = df["title"].fillna("").astype(str)
    df["location"] = df["location"].fillna("Unspecified").astype(str)
    df["salary_range"] = df["salary_range"].fillna("").astype(str)
    df["employment_type_norm"] = df["employment_type"].apply(normalize_employment_type)

    # Combine job text sections into a unified posting body matching how job seekers paste postings.
    # Avoid binary flags like has_company_logo or has_company_profile so unverified companies
    # or standalone job descriptions are never unfairly penalized.
    df["raw_body"] = (
        df["company_profile"].fillna("").astype(str)
        + "\n"
        + df["description"].fillna("").astype(str)
        + "\n"
        + df["requirements"].fillna("").astype(str)
        + "\n"
        + df["benefits"].fillna("").astype(str)
    ).str.strip()

    df["clean_title"] = df["title"].apply(clean_job_text)
    df["clean_body"] = df["raw_body"].apply(clean_job_text)
    df["clean_location"] = df["location"].apply(clean_job_text)

    # Drop rows with completely empty title and body (if any)
    df = df[(df["clean_title"].str.len() > 0) & (df["clean_body"].str.len() >= 15)].copy()

    # Deduplicate exact postings before splitting so identical ads never leak across train and test sets
    df_dedup = df.drop_duplicates(subset=["clean_title", "clean_body", "clean_location"]).reset_index(drop=True)

    dedup_total = int(len(df_dedup))
    dedup_fraud = int(df_dedup["fraudulent"].sum())
    dedup_genuine = dedup_total - dedup_fraud

    dataset_stats = {
        "dataset_name": "Employment Scam Aegean Dataset (EMSCAD)",
        "raw_total_postings": raw_total,
        "raw_fraudulent_postings": raw_fraud,
        "raw_genuine_postings": raw_genuine,
        "raw_fraud_rate_percent": round((raw_fraud / raw_total) * 100.0, 2),
        "duplicates_removed": raw_total - dedup_total,
        "deduplicated_total_postings": dedup_total,
        "deduplicated_fraudulent_postings": dedup_fraud,
        "deduplicated_genuine_postings": dedup_genuine,
        "deduplicated_fraud_rate_percent": round((dedup_fraud / dedup_total) * 100.0, 2),
    }

    feature_cols = [
        "clean_title",
        "clean_body",
        "clean_location",
        "employment_type_norm",
        "salary_range",
        "raw_body",
        "fraudulent",
    ]
    return df_dedup[feature_cols], dataset_stats


if __name__ == "__main__":
    prepared_df, stats = load_and_prepare_emscad()
    print("Prepared EMSCAD dataset successfully:")
    for k, v in stats.items():
        print(f"  {k}: {v}")
