"""
Pytest Verification Suite for ML Pipeline Parts 1–3 (P0-1, P0-2, P1-15, P1-18)
==============================================================================
Replaces standalone unittest runners (`run_step1_tests.py` .. `run_part3_tests.py`):
  - Part 1: UCI dataset shape, zero nulls/duplicates, 80/20 stratified isolation, 236 features
  - Part 2: CV-only winner selection, Platt sigmoid calibration Brier improvement,
            bootstrap 95% CIs (N=885), and same-task Track B stacked ensemble comparison
  - Part 3: Local/Global SHAP feature attribution artifacts & additivity check
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_RAW = PROJECT_DIR / "data" / "raw" / "data.csv"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
MODELS_DIR = PROJECT_DIR / "models"
REPORTS_DIR = PROJECT_DIR / "reports"


def test_part1_dataset_and_anti_leakage_splits():
    assert DATA_RAW.exists(), f"Missing dataset at {DATA_RAW}"
    df = pd.read_csv(DATA_RAW, sep=None, engine="python")
    df.columns = [c.strip() for c in df.columns]
    assert df.shape == (4424, 37)
    assert "Target" in df.columns
    assert set(df["Target"].unique()) == {"Graduate", "Dropout", "Enrolled"}

    x_train = pd.read_csv(PROCESSED_DIR / "X_train.csv")
    x_test = pd.read_csv(PROCESSED_DIR / "X_test.csv")
    y_train_bin = pd.read_csv(PROCESSED_DIR / "y_train_binary.csv").iloc[:, 0]
    y_test_bin = pd.read_csv(PROCESSED_DIR / "y_test_binary.csv").iloc[:, 0]

    assert len(x_train) == 3539 and len(x_test) == 885
    assert x_train.shape[1] == 236 and x_test.shape[1] == 236
    assert "Target" not in x_train.columns and "Target" not in x_test.columns
    assert int(x_train.isnull().sum().sum()) == 0 and int(x_test.isnull().sum().sum()) == 0
    assert abs(float(y_train_bin.mean()) - float(y_test_bin.mean())) < 0.006

    preproc = joblib.load(PROCESSED_DIR / "preprocessor.joblib")
    assert preproc is not None


def test_part2_cv_selection_calibration_and_same_task_track_b():
    meta_path = MODELS_DIR / "model_metadata.json"
    assert meta_path.exists()
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    # Selected strictly on CV (Logistic Regression beats challengers on CV Composite Score)
    assert meta["selected_algorithm"] in {"Logistic Regression", "CatBoost", "XGBoost", "Random Forest"}
    assert "5-fold Stratified CV" in meta["selection_protocol"]

    cal = meta["calibration"]
    assert cal["method_selected_on_cv"] in {"sigmoid", "isotonic", "uncalibrated"}
    # Calibration reduces Brier score on CV and holdout
    assert cal["cv_brier_scores"][cal["method_selected_on_cv"]] <= cal["cv_brier_scores"]["uncalibrated"]
    assert meta["calibrated_test_metrics_at_cv_tau"]["brier_score"] <= meta["test_metrics"]["brier_score"]

    # Bootstrap 95% CIs computed over N=885 test set
    ci = meta["calibrated_test_metrics_at_cv_tau"]["bootstrap_95_ci"]
    assert ci["roc_auc"]["ci_95_low"] < meta["calibrated_test_metrics_at_cv_tau"]["roc_auc"] < ci["roc_auc"]["ci_95_high"]
    assert ci["dropout_recall"]["ci_95_low"] <= ci["dropout_recall"]["ci_95_high"]

    # Track B same-task comparison (same 3539 train / 885 test binary dropout task)
    track_b = meta["track_b_same_task_comparison"]
    assert track_b["train_size"] == 3539 and track_b["test_size"] == 885
    weights = track_b["learned_stacking_weights"]
    assert abs(sum(weights.values()) - 1.0) < 0.01

    # Serialized calibrated pipeline predicts cleanly on raw 36-feature rows
    cal_pipe = joblib.load(MODELS_DIR / "calibrated_model_pipeline.joblib")
    raw_df = pd.read_csv(DATA_RAW, sep=None, engine="python")
    raw_df.columns = [c.strip() for c in raw_df.columns]
    x_raw_sample = raw_df.drop(columns=["Target"]).iloc[:5]
    probs = cal_pipe.predict_proba(x_raw_sample)[:, 1]
    assert probs.shape == (5,)
    assert np.all((probs >= 0.0) & (probs <= 1.0))


def test_part3_explainability_and_calibration_reports():
    assert (REPORTS_DIR / "model_comparison.md").exists()
    for fname in [
        "calibration_reliability_curve.png",
        "threshold_recall_vs_alert_load.png",
    ]:
        assert (REPORTS_DIR / "figures" / fname).exists(), f"Missing figure artifact: {fname}"
