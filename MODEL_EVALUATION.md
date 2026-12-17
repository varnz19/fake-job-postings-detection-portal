# JobShield – Machine Learning Evaluation & Reliability Report

## 1. Dataset Overview

JobShield is trained on the **Employment Scam Aegean Dataset (EMSCAD)** compiled by the Laboratory of Information and Communication Systems Security at the University of the Aegean.

| Dataset Property | Value |
| :--- | :--- |
| Raw Total Job Postings | **17,880** |
| Raw Genuine Postings (`fraudulent = 0`) | **17,014** (95.16%) |
| Raw Fraudulent Postings (`fraudulent = 1`) | **866** (4.84%) |
| Exact Duplicate Postings Removed Pre-Split | **444** |
| Deduplicated Total Postings | **17,436** |
| Deduplicated Genuine / Fraudulent | **16,585** / **851** (4.88% fraud) |
| Train / Test Split Strategy | Stratified 80% / 20% (`random_state=42`) |
| Training Set Size | **13,948** (681 fraudulent) |
| Held-Out Test Set Size | **3,488** (170 fraudulent) |

---

## 2. Leakage Prevention & Train-Serve Alignment

Three common EMSCAD modeling pitfalls were specifically addressed in `backend/ml/preprocessing.py` and `backend/ml/prepare_dataset.py`:

1. **Deduplication Prior to Splitting:** EMSCAD contains 444 exact duplicate `(title, body, location)` records. Removing duplicates *before* `train_test_split` ensures identical job postings never cross between training and test partitions.
2. **Token Normalization Across Hashed & Live Entities:** Raw EMSCAD text replaces URLs, emails, and phone numbers with SHA-256 placeholders (`#URL_<hash>#`, `#EMAIL_<hash>#`, `#PHONE_<hash>#`). Left unnormalized, linear classifiers memorize company-specific hashes and fail on real URLs submitted by users. Both EMSCAD placeholders and live URLs/emails/phone numbers are normalized to unified `urltoken`, `emailtoken`, and `phonetoken` tokens.
3. **Eliminating Unverified-Company Bias:** Raw EMSCAD includes scrape-specific binary columns such as `has_company_logo` and separate `company_profile` fields. Relying on missingness of those fields falsely penalizes unfamiliar startups or users who paste a standalone job description. JobShield unifies `[company_profile, description, requirements, benefits]` into a single posting body matching live user form submissions and excludes scrape-artifact indicators.

---

## 3. Feature Engineering & Pipeline Architecture

All transformations are encapsulated inside a single scikit-learn `Pipeline` + `ColumnTransformer` fitted strictly on `X_train`:

- **`title_tfidf`**: Unigram + bigram `TfidfVectorizer(ngram_range=(1, 2), max_features=6000, min_df=2, sublinear_tf=True)` on normalized job title.
- **`body_tfidf`**: Unigram + bigram `TfidfVectorizer(ngram_range=(1, 2), max_features=35000, min_df=2, sublinear_tf=True, stop_words="english")` on normalized job posting body.
- **`location_tfidf`**: Unigram + bigram `TfidfVectorizer(ngram_range=(1, 2), max_features=2000, min_df=2)` on normalized location.
- **`employment_ohe`**: `OneHotEncoder(handle_unknown="ignore")` on standardized employment type.
- **`structure_num`**: Custom `TextStructureExtractor` + `StandardScaler` computing log character/word lengths, uppercase character ratio, exclamation density, digit ratio, currency mentions, structured salary presence, and embedded URL/email/phone counts.

---

## 4. Candidate Comparison (3-Fold Stratified CV on Training Split)

Model selection and probability decision-threshold tuning were conducted exclusively using 3-fold out-of-fold cross-validation on the 13,948-sample training split (maximizing Fraud F1 subject to False-Positive Rate $\le 1.2\%$):

| Candidate Model (Training 3-Fold OOF CV) | Optimal Threshold | ROC-AUC | PR-AUC | Fraud Precision | Fraud Recall | Fraud F1 | False-Positive Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Calibrated Logistic Regression (`class_weight="balanced"`) | 0.340 | 0.9755 | 0.8521 | 81.41% | 77.83% | 0.7958 | 0.91% |
| **Calibrated Linear SVM (`class_weight="balanced"`) — Selected** | **0.415** | **0.9797** | **0.8958** | **90.02%** | **78.12%** | **0.8365** | **0.44%** |

Platt sigmoid calibration (`CalibratedClassifierCV(method="sigmoid", cv=5)`) maps the class-balanced Linear SVM margin back to calibrated empirical fraud probabilities (`Brier Score = 0.0096` on test), preventing inflated baseline risk scores on ordinary job postings.

---

## 5. Held-Out Stratified Test Set Evaluation (`n = 3,488`)

Evaluated once on the untouched 20% test partition at the training-selected threshold (`0.415`):

| Metric | Held-Out Test Value (`thr = 0.415`) | Reference at Default `thr = 0.500` |
| :--- | :---: | :---: |
| **ROC-AUC** | **0.9916** | 0.9916 |
| **PR-AUC (Average Precision)** | **0.9339** | 0.9339 |
| **Brier Calibration Score** (lower is better) | **0.0096** | 0.0096 |
| **Fraud-Class Precision** | **90.62%** (0.9062) | 91.39% (0.9139) |
| **Fraud-Class Recall** | **85.29%** (0.8529) | 81.18% (0.8118) |
| **Fraud-Class F1-Score** | **87.88%** (0.8788) | 85.98% (0.8598) |
| **Genuine-Class Precision / Recall** | **99.25% / 99.55%** | 99.04% / 99.61% |
| **False-Positive Rate (FPR)** | **0.45%** (15 / 3,318) | 0.39% (13 / 3,318) |
| **Overall Accuracy** | **98.85%** | 98.71% |

### Held-Out Confusion Matrix (`threshold = 0.415`)

| | Predicted Genuine (`0`) | Predicted Fraudulent (`1`) |
| :--- | :---: | :---: |
| **Actual Genuine (`3,318`)** | **3,303** (True Negatives) | **15** (False Positives) |
| **Actual Fraudulent (`170`)** | **25** (False Negatives) | **145** (True Positives) |

---

## 6. Fraud Risk Score vs. Prediction Confidence

JobShield explicitly separates two concepts that are frequently conflated:

1. **Fraud Risk Score (`0–100`) / Calibrated Fraud Probability:** Estimates how closely the submitted posting matches historical scam text patterns ($P(\text{fraud} \mid x)$).
2. **Prediction Confidence (`50.0%–98.5%`):** Measures the statistical margin separating the calibrated probability from the `41.5%` classification boundary (capped below 100% so statistical confidence is never misrepresented as certainty). Thus, a legitimate posting with an `11/100` risk score appropriately displays high confidence (`~89%`) in the *Potentially Genuine* classification, while a borderline `43/100` score displays lower borderline confidence (`~54%`).

---

## 7. Known Dataset & Model Limitations

1. **Temporal Distribution Shift:** EMSCAD postings originate from 2012–2014 English job boards. Modern recruitment frauds—such as WhatsApp/Telegram "app-optimization" task scams, cryptocurrency deposit lures, or LLM-authored phishing listings—may use vocabulary absent from historical training data.
2. **No External Corporate or Identity Verification:** JobShield analyzes submitted text and structural metadata offline. If an attacker copies a genuine company's job description verbatim while impersonating a recruiter, the text will score low risk because corporate registration and recruiter authorization are not verified externally.
3. **Short or Unconventional Listings:** Brief startup postings that omit concrete responsibilities or technical requirements carry higher statistical uncertainty and may receive moderate risk scores.
