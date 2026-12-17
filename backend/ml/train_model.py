from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import warnings

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import LinearSVC

# Ensure backend root is importable when running directly
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from ml.prepare_dataset import load_and_prepare_emscad  # noqa: E402
from ml.preprocessing import TextStructureExtractor  # noqa: E402

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_OUTPUT_PATH = ARTIFACTS_DIR / "jobshield_model.joblib"
METRICS_OUTPUT_PATH = ARTIFACTS_DIR / "evaluation_metrics.json"


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "title_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    max_features=6000,
                    min_df=2,
                    sublinear_tf=True,
                ),
                "clean_title",
            ),
            (
                "body_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    max_features=35000,
                    min_df=2,
                    sublinear_tf=True,
                    stop_words="english",
                ),
                "clean_body",
            ),
            (
                "location_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    max_features=2000,
                    min_df=2,
                ),
                "clean_location",
            ),
            (
                "employment_ohe",
                OneHotEncoder(handle_unknown="ignore"),
                ["employment_type_norm"],
            ),
            (
                "structure_num",
                Pipeline(
                    steps=[
                        ("extract", TextStructureExtractor()),
                        ("scale", StandardScaler()),
                    ]
                ),
                ["raw_body", "salary_range"],
            ),
        ],
        remainder="drop",
    )


def select_threshold_on_train_oof(y_train: np.ndarray, oof_probs: np.ndarray) -> float:
    """
    Choose probability decision threshold strictly from training out-of-fold probabilities
    to maximize Fraud F1-score while keeping False Positive Rate <= 1.2%.
    """
    best_thr = 0.40
    best_f1 = -1.0

    for thr in np.linspace(0.25, 0.65, 81):
        preds = (oof_probs >= thr).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_train, preds).ravel()
        fpr = fp / max(fp + tn, 1)
        if fpr > 0.012:
            continue
        score = f1_score(y_train, preds, zero_division=0)
        if score > best_f1:
            best_f1 = score
            best_thr = float(round(thr, 3))

    return best_thr


def extract_averaged_linear_weights(calibrated_clf: CalibratedClassifierCV) -> np.ndarray:
    """Average linear coefficients across calibrated CV fold estimators for transparent explanations."""
    coefs = []
    for cc in calibrated_clf.calibrated_classifiers_:
        est = cc.estimator
        if hasattr(est, "coef_"):
            coef = np.asarray(est.coef_).ravel()
            coefs.append(coef)
    if not coefs:
        raise RuntimeError("Underlying estimator does not expose linear coefficients.")
    return np.mean(np.vstack(coefs), axis=0)


def evaluate_predictions(y_true: np.ndarray, probs: np.ndarray, threshold: float) -> dict:
    preds = (probs >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, preds).ravel()

    fraud_precision = float(precision_score(y_true, preds, pos_label=1, zero_division=0))
    fraud_recall = float(recall_score(y_true, preds, pos_label=1, zero_division=0))
    fraud_f1 = float(f1_score(y_true, preds, pos_label=1, zero_division=0))

    genuine_precision = float(precision_score(y_true, preds, pos_label=0, zero_division=0))
    genuine_recall = float(recall_score(y_true, preds, pos_label=0, zero_division=0))
    genuine_f1 = float(f1_score(y_true, preds, pos_label=0, zero_division=0))

    fpr = float(fp / max(fp + tn, 1))
    fnr = float(fn / max(fn + tp, 1))

    return {
        "threshold": round(threshold, 3),
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, probs)), 4),
        "pr_auc": round(float(average_precision_score(y_true, probs)), 4),
        "brier_score": round(float(brier_score_loss(y_true, probs)), 4),
        "fraud_class": {
            "precision": round(fraud_precision, 4),
            "recall": round(fraud_recall, 4),
            "f1_score": round(fraud_f1, 4),
        },
        "genuine_class": {
            "precision": round(genuine_precision, 4),
            "recall": round(genuine_recall, 4),
            "f1_score": round(genuine_f1, 4),
        },
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "confusion_matrix": {
            "true_negatives": int(tn),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_positives": int(tp),
        },
    }


def train_and_evaluate() -> dict:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/5] Loading and deduplicating EMSCAD dataset...")
    df, dataset_stats = load_and_prepare_emscad()
    X = df.drop(columns=["fraudulent"])
    y = df["fraudulent"].values.astype(int)

    print("[2/5] Performing stratified 80/20 train/test split (zero duplicate leakage)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    candidates = {
        "Calibrated Logistic Regression (Balanced + TF-IDF)": lambda: Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    CalibratedClassifierCV(
                        estimator=LogisticRegression(
                            class_weight="balanced",
                            C=2.0,
                            max_iter=1000,
                            random_state=42,
                        ),
                        method="sigmoid",
                        cv=5,
                    ),
                ),
            ]
        ),
        "Calibrated Linear SVM (Balanced + TF-IDF)": lambda: Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    CalibratedClassifierCV(
                        estimator=LinearSVC(
                            class_weight="balanced",
                            C=0.7,
                            dual=True,
                            max_iter=10000,
                            random_state=42,
                        ),
                        method="sigmoid",
                        cv=5,
                    ),
                ),
            ]
        ),
    }

    print("[3/5] Comparing candidate models using 3-fold stratified CV strictly on training split...")
    cv_splitter = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    candidate_cv_summaries = {}
    best_model_name = None
    best_cv_f1 = -1.0
    best_threshold = 0.40

    for name, builder in candidates.items():
        oof_probs = cross_val_predict(
            builder(), X_train, y_train, cv=cv_splitter, method="predict_proba", n_jobs=1
        )[:, 1]
        opt_thr = select_threshold_on_train_oof(y_train, oof_probs)
        cv_metrics = evaluate_predictions(y_train, oof_probs, opt_thr)
        candidate_cv_summaries[name] = cv_metrics
        print(
            f"  -> {name}: Train-CV PR-AUC={cv_metrics['pr_auc']:.4f}, "
            f"ROC-AUC={cv_metrics['roc_auc']:.4f}, "
            f"Fraud F1={cv_metrics['fraud_class']['f1_score']:.4f} @ thr={opt_thr}"
        )
        if cv_metrics["fraud_class"]["f1_score"] > best_cv_f1:
            best_cv_f1 = cv_metrics["fraud_class"]["f1_score"]
            best_model_name = name
            best_threshold = opt_thr

    assert best_model_name is not None
    print(f"[4/5] Fitting selected model '{best_model_name}' on full training set...")
    final_pipeline = candidates[best_model_name]()
    final_pipeline.fit(X_train, y_train)

    print("[5/5] Evaluating once on held-out stratified test set...")
    test_probs = final_pipeline.predict_proba(X_test)[:, 1]
    test_metrics = evaluate_predictions(y_test, test_probs, best_threshold)
    default_05_metrics = evaluate_predictions(y_test, test_probs, 0.50)

    preprocessor: ColumnTransformer = final_pipeline.named_steps["preprocessor"]
    classifier: CalibratedClassifierCV = final_pipeline.named_steps["classifier"]
    feature_names = [str(f) for f in preprocessor.get_feature_names_out()]
    averaged_coef = extract_averaged_linear_weights(classifier)

    # Top global features learned across the dataset for model transparency report
    top_pos_idx = np.argsort(averaged_coef)[-20:][::-1]
    top_neg_idx = np.argsort(averaged_coef)[:20]
    top_global_fraud_features = [
        {"feature": feature_names[i], "weight": round(float(averaged_coef[i]), 4)}
        for i in top_pos_idx
    ]
    top_global_genuine_features = [
        {"feature": feature_names[i], "weight": round(float(averaged_coef[i]), 4)}
        for i in top_neg_idx
    ]

    trained_at = datetime.now(timezone.utc).isoformat()

    report = {
        "trained_at": trained_at,
        "selected_model": best_model_name,
        "decision_threshold": best_threshold,
        "dataset": dataset_stats,
        "split": {
            "strategy": "Stratified 80/20 split after exact deduplication",
            "random_state": 42,
            "train_samples": int(len(X_train)),
            "train_fraud_samples": int(y_train.sum()),
            "test_samples": int(len(X_test)),
            "test_fraud_samples": int(y_test.sum()),
        },
        "training_cv_comparison": candidate_cv_summaries,
        "held_out_test_metrics": test_metrics,
        "held_out_test_metrics_at_0_50": default_05_metrics,
        "top_global_fraud_features": top_global_fraud_features,
        "top_global_genuine_features": top_global_genuine_features,
        "limitations": [
            "Trained on the Employment Scam Aegean Dataset (EMSCAD, 2012-2014 English job postings); modern scam patterns (e.g., Telegram/WhatsApp task scams or crypto-payment recruitment lures) may differ from historical text distributions.",
            "Predictions reflect statistical similarity to fraudulent vs. legitimate job text and do not verify corporate registration, recruiter identity, or domain ownership.",
            "Unusual or brief legitimate job postings from new startups may receive elevated risk scores if they omit concrete technical requirements or role specifics.",
        ],
    }

    artifact_bundle = {
        "pipeline": final_pipeline,
        "model_name": best_model_name,
        "decision_threshold": best_threshold,
        "feature_names": feature_names,
        "averaged_coef": averaged_coef,
        "trained_at": trained_at,
        "metrics_summary": test_metrics,
        "dataset_stats": dataset_stats,
    }

    joblib.dump(artifact_bundle, MODEL_OUTPUT_PATH, compress=3)
    with open(METRICS_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nSaved trained model bundle to: {MODEL_OUTPUT_PATH}")
    print(f"Saved evaluation metrics to:   {METRICS_OUTPUT_PATH}")
    print(
        f"Held-out Test Results ({best_model_name} @ thr={best_threshold}):\n"
        f"  ROC-AUC:         {test_metrics['roc_auc']:.4f}\n"
        f"  PR-AUC:          {test_metrics['pr_auc']:.4f}\n"
        f"  Fraud Precision: {test_metrics['fraud_class']['precision']:.4f}\n"
        f"  Fraud Recall:    {test_metrics['fraud_class']['recall']:.4f}\n"
        f"  Fraud F1-Score:  {test_metrics['fraud_class']['f1_score']:.4f}\n"
        f"  False Pos Rate:  {test_metrics['false_positive_rate']:.4f}\n"
        f"  Confusion Mat:   {test_metrics['confusion_matrix']}"
    )
    return report


if __name__ == "__main__":
    train_and_evaluate()
