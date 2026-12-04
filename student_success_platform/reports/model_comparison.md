# Candidate Model Benchmark & Selection Audit Report (CV-Selected + Calibrated)

**Selected Algorithm (CV-Only Ranking):** **Logistic Regression**  
**Protocol:** 5-Fold Stratified Cross-Validation on `X_train` (`N=3,539`) for model selection, probability calibration, and `tau_risk` selection. Holdout `X_test` (`N=885`) touched **once**.

## 1. Track A Candidate Comparison (CV Selection + Single Holdout Test w/ 95% Bootstrap CIs)

| Algorithm | CV Macro F1 | CV Score | Test Acc | Macro F1 | Dropout Recall (95% CI) | ROC-AUC (95% CI) | Brier | FN / FP |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | 0.8498 | 0.8566 | 86.10% | 0.8432 | 81.69% (0.771–0.858) | 0.9133 (0.889–0.933) | 0.1062 | 52 / 71 |
| CatBoost | 0.8546 | 0.8467 | 85.88% | 0.8381 | 78.17% (0.734–0.825) | 0.9174 (0.895–0.936) | 0.1022 | 62 / 63 |
| XGBoost | 0.8531 | 0.8453 | 84.97% | 0.8271 | 76.06% (0.712–0.807) | 0.9114 (0.887–0.931) | 0.1039 | 68 / 65 |
| Random Forest | 0.8425 | 0.8365 | 86.55% | 0.8453 | 78.52% (0.737–0.829) | 0.9118 (0.887–0.933) | 0.1112 | 61 / 58 |

> **Statistical Note:** Across `N=885` holdout records, bootstrap 95% confidence intervals overlap across Logistic Regression, CatBoost, Random Forest, and XGBoost—so small metric differences lie within finite-sample noise.

## 2. Probability Calibration & CV Threshold Justification (`tau_risk`)

- **Selected Calibration Method (CV Brier):** `sigmoid` (CV Brier Scores: `{'uncalibrated': 0.099, 'sigmoid': 0.091, 'isotonic': 0.0916}`)
- **CV-Selected Decision Threshold (`tau_risk`):** `0.27`
- **Calibrated Holdout Metrics at `tau_risk=0.27`:** Accuracy `84.18%`, Dropout Recall `83.80%` (95% CI: 0.7972–0.8763), ROC-AUC `0.9140`, Brier `0.0960`.

## 3. Same-Task Track A vs. Track B Comparison (Corrected)

- **Task & Split:** `BINARY (Dropout vs Persistent — same 80/20 split & target as Track A)` (Train=3539, Test=885).
- **CV-Fit Stacking Weights:** `{'early_xgb': 0.2128, 'engage_rf': 0.1174, 'mastery_catboost': 0.1994, 'global_catboost': 0.4704}`.
- **Track B Holdout Metrics (@0.50):** Accuracy `89.04%`, Macro F1 `0.8724`, Dropout Recall `80.28%`, ROC-AUC `0.9361` (95% CI: 0.9158–0.9549), Brier `0.0827`.
- **Deprecated Claim Notice:** Archived archive/train_ensemble.py previously reported 91.18% acc / 0.9569 AUC by dropping all 794 'Enrolled' students (evaluating only Graduate vs Dropout) and hardcoding [0.10, 0.15, 0.35, 0.40] weights.

## 4. Domain Scope & Limitations

- Trained on UCI Dataset ID 697 (Portuguese higher-education records). **No accuracy claim is made on REVA University students**, as real institutional longitudinal outcomes are not yet collected.
- Predictions serve strictly as supportive advisor signals, never punitive automated grading.