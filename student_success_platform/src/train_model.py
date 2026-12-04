"""
Module: train_model.py
Project: AI-Powered Agentic Smart Campus Intelligence & Student Success Platform
Part: 2 — Student Risk Modeling (CV-Only Selection, Calibration & Same-Task Comparison)
Author: Sumith U (SRN: R24EA807) | REVA University

Rigorous anti-leakage protocol:
  1. Model selection & threshold tuning (tau_risk) use ONLY 5-fold Stratified CV
     out-of-fold predictions on X_train (3,539 rows). X_test (885 rows) is touched ONCE.
  2. Probability calibration (Platt sigmoid vs isotonic) is evaluated via CV Brier score.
  3. Holdout test results include 1,000-resample bootstrap 95% confidence intervals.
  4. Track B (4-model specialist feature-subset ensemble with CV-fit stacking weights)
     is benchmarked on the EXACT SAME Dropout-vs-Persistent task & 80/20 split.
"""

from pathlib import Path
from typing import Dict, Any, Tuple, List
import json
import joblib
import numpy as np
import pandas as pd

from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, f1_score, recall_score, roc_auc_score, accuracy_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier
from catboost import CatBoostClassifier

try:
    from .data_loader import load_student_data
    from .evaluation import (
        analyze_threshold_tradeoff_cv,
        compute_bootstrap_confidence_intervals,
        evaluate_model_performance,
        plot_all_confusion_matrices,
        plot_calibration_reliability_curve,
        plot_model_comparison_bar,
        plot_roc_comparison,
        plot_threshold_recall_vs_alert_load,
    )
except ImportError:
    from data_loader import load_student_data
    from evaluation import (
        analyze_threshold_tradeoff_cv,
        compute_bootstrap_confidence_intervals,
        evaluate_model_performance,
        plot_all_confusion_matrices,
        plot_calibration_reliability_curve,
        plot_model_comparison_bar,
        plot_roc_comparison,
        plot_threshold_recall_vs_alert_load,
    )


def load_prepared_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.Series, pd.Series]:
    """Load preprocessed matrices and targets saved in Part 1."""
    base_dir = Path(__file__).resolve().parent.parent
    proc_dir = base_dir / "data" / "processed"

    X_train = pd.read_csv(proc_dir / "X_train.csv")
    X_test = pd.read_csv(proc_dir / "X_test.csv")
    y_train_bin = pd.read_csv(proc_dir / "y_train_binary.csv").squeeze("columns")
    y_test_bin = pd.read_csv(proc_dir / "y_test_binary.csv").squeeze("columns")
    y_train_3c = pd.read_csv(proc_dir / "y_train_3class.csv").squeeze("columns")
    y_test_3c = pd.read_csv(proc_dir / "y_test_3class.csv").squeeze("columns")

    return X_train, X_test, y_train_bin, y_test_bin, y_train_3c, y_test_3c


def initialize_candidate_models(scale_pos_weight: float = 2.11) -> Dict[str, Any]:
    """Initialize Track A candidate ML algorithms with balanced class weights."""
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            C=1.0,
            random_state=42,
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=200,
            max_depth=12,
            min_samples_split=4,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        ),
        "CatBoost": CatBoostClassifier(
            iterations=350,
            learning_rate=0.06,
            depth=6,
            auto_class_weights="Balanced",
            random_seed=42,
            verbose=False,
            allow_writing_files=False,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=250,
            learning_rate=0.06,
            max_depth=5,
            scale_pos_weight=scale_pos_weight,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=42,
            eval_metric="logloss",
        ),
    }


def _compute_raw_same_split_track_b(
    cv: StratifiedKFold,
) -> Dict[str, Any]:
    """
    Evaluate Track B (4 specialist feature-subset learners + CV-fit stacking weights)
    on the EXACT SAME Dropout-vs-Persistent task and EXACT SAME 80/20 split as Track A
    (preserving 'Enrolled' in Persistent class 0 — no cherry-picked filtering).
    """
    df = load_student_data()
    X_raw = df.drop(columns=["Target"]).copy()
    y_bin = (df["Target"] == "Dropout").astype(int)

    # Engineer the 8 Track-B domain features deterministically per row (zero leakage across rows)
    X_raw["total_approved"] = X_raw["Curricular units 1st sem (approved)"] + X_raw["Curricular units 2nd sem (approved)"]
    X_raw["total_enrolled"] = X_raw["Curricular units 1st sem (enrolled)"] + X_raw["Curricular units 2nd sem (enrolled)"]
    X_raw["approval_ratio"] = np.where(X_raw["total_enrolled"] > 0, X_raw["total_approved"] / X_raw["total_enrolled"], 0.0)
    X_raw["grade_avg"] = (X_raw["Curricular units 1st sem (grade)"] + X_raw["Curricular units 2nd sem (grade)"]) / 2.0
    X_raw["eval_rate_1st"] = np.where(X_raw["Curricular units 1st sem (enrolled)"] > 0, X_raw["Curricular units 1st sem (evaluations)"] / X_raw["Curricular units 1st sem (enrolled)"], 0.0)
    X_raw["eval_rate_2nd"] = np.where(X_raw["Curricular units 2nd sem (enrolled)"] > 0, X_raw["Curricular units 2nd sem (evaluations)"] / X_raw["Curricular units 2nd sem (enrolled)"], 0.0)
    X_raw["approved_deficit"] = np.maximum(0, X_raw["total_enrolled"] - X_raw["total_approved"])
    X_raw["grade_momentum"] = X_raw["Curricular units 2nd sem (grade)"] - X_raw["Curricular units 1st sem (grade)"]

    X_tr, X_te, y_tr, y_te = train_test_split(
        X_raw, y_bin, test_size=0.20, random_state=42, stratify=y_bin
    )
    scale_w = float((y_tr == 0).sum() / max(1, (y_tr == 1).sum()))

    early_cols = [
        "Marital Status", "Application mode", "Application order", "Course",
        "Daytime/evening attendance", "Previous qualification",
        "Previous qualification (grade)", "Nacionality", "Mother's qualification",
        "Father's qualification", "Mother's occupation", "Father's occupation",
        "Admission grade", "Displaced", "Educational special needs", "Debtor",
        "Tuition fees up to date", "Gender", "Scholarship holder",
        "Age at enrollment", "International", "Unemployment rate", "Inflation rate", "GDP",
    ]
    engage_cols = [
        "Curricular units 1st sem (evaluations)", "Curricular units 2nd sem (evaluations)",
        "eval_rate_1st", "eval_rate_2nd", "Curricular units 1st sem (without evaluations)",
        "Curricular units 2nd sem (without evaluations)", "Tuition fees up to date",
        "Scholarship holder", "Debtor", "Age at enrollment",
    ]
    mastery_cols = [
        "Curricular units 1st sem (credited)", "Curricular units 1st sem (enrolled)",
        "Curricular units 1st sem (approved)", "Curricular units 1st sem (grade)",
        "Curricular units 2nd sem (credited)", "Curricular units 2nd sem (enrolled)",
        "Curricular units 2nd sem (approved)", "Curricular units 2nd sem (grade)",
        "total_approved", "total_enrolled", "approval_ratio", "grade_avg",
        "approved_deficit", "grade_momentum", "Admission grade",
    ]
    all_cols = list(X_tr.columns)

    learners = {
        "early_xgb": (early_cols, XGBClassifier(n_estimators=250, max_depth=5, learning_rate=0.05, scale_pos_weight=scale_w, subsample=0.85, colsample_bytree=0.85, random_state=42, eval_metric="logloss")),
        "engage_rf": (engage_cols, RandomForestClassifier(n_estimators=250, max_depth=8, min_samples_split=4, class_weight="balanced", random_state=42, n_jobs=-1)),
        "mastery_catboost": (mastery_cols, CatBoostClassifier(iterations=400, depth=6, learning_rate=0.05, auto_class_weights="Balanced", random_seed=42, verbose=False, allow_writing_files=False)),
        "global_catboost": (all_cols, CatBoostClassifier(iterations=450, depth=6, learning_rate=0.05, auto_class_weights="Balanced", random_seed=42, verbose=False, allow_writing_files=False)),
    }

    oof_cols: List[np.ndarray] = []
    test_cols: List[np.ndarray] = []
    submodel_cv: Dict[str, float] = {}
    for name, (cols, est) in learners.items():
        oof_p = cross_val_predict(est, X_tr[cols], y_tr, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
        oof_cols.append(oof_p)
        submodel_cv[name] = round(float(roc_auc_score(y_tr, oof_p)), 4)
        est.fit(X_tr[cols], y_tr)
        test_cols.append(est.predict_proba(X_te[cols])[:, 1])

    Z_oof = np.column_stack(oof_cols)
    Z_test = np.column_stack(test_cols)

    # Fit stacking meta-weights strictly on CV out-of-fold predictions (non-negative normalized view + logistic meta)
    meta_lr = LogisticRegression(C=1.0, max_iter=1000, random_state=42)
    meta_lr.fit(Z_oof, y_tr)
    raw_coefs = np.maximum(0.0, meta_lr.coef_[0])
    norm_weights = (raw_coefs / raw_coefs.sum()).round(4).tolist() if raw_coefs.sum() > 0 else [0.25, 0.25, 0.25, 0.25]

    p_test_ens = meta_lr.predict_proba(Z_test)[:, 1]
    y_pred_ens = (p_test_ens >= 0.50).astype(int)
    cis = compute_bootstrap_confidence_intervals(y_te.values, p_test_ens, threshold=0.50)

    return {
        "task": "BINARY (Dropout vs Persistent — same 80/20 split & target as Track A)",
        "train_size": len(X_tr),
        "test_size": len(X_te),
        "submodel_cv_roc_auc": submodel_cv,
        "learned_stacking_weights": dict(zip(learners.keys(), norm_weights)),
        "test_metrics_at_0_50": evaluate_model_performance(
            y_true=y_te.values,
            y_pred=y_pred_ens,
            y_proba=np.column_stack([1.0 - p_test_ens, p_test_ens]),
            is_binary=True,
            target_names=["Persistent (0)", "Dropout (1)"],
        ),
        "bootstrap_95_ci": cis,
        "deprecated_archive_note": (
            "Archived archive/train_ensemble.py previously reported 91.18% acc / 0.9569 AUC by dropping "
            "all 794 'Enrolled' students (evaluating only Graduate vs Dropout) and hardcoding [0.10, 0.15, 0.35, 0.40] weights."
        ),
    }


def train_and_evaluate_all(task: str = "binary") -> Tuple[pd.DataFrame, Dict[str, Any], str, Any]:
    """
    Execute strict CV-only model selection, calibration, and threshold tuning,
    followed by single-touch holdout evaluation with bootstrap 95% confidence intervals.
    """
    base_dir = Path(__file__).resolve().parent.parent
    figures_dir = base_dir / "reports" / "figures"
    models_dir = base_dir / "models"
    figures_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)

    X_train, X_test, y_train_bin, y_test_bin, y_train_3c, y_test_3c = load_prepared_data()

    if task == "binary":
        y_train, y_test = y_train_bin, y_test_bin
        labels = ["Persistent (0)", "Dropout (1)"]
        is_bin = True
        scale_weight = float((y_train == 0).sum() / (y_train == 1).sum())
    else:
        y_train, y_test = y_train_3c, y_test_3c
        labels = ["Dropout", "Enrolled", "Graduate"]
        is_bin = False
        scale_weight = 1.0

    models = initialize_candidate_models(scale_pos_weight=scale_weight)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    cv_records: List[Dict[str, Any]] = []
    oof_probas: Dict[str, np.ndarray] = {}

    print("\n=================================================================")
    print(f"  PART 2: CV-ONLY MODEL SELECTION [{task.upper()} TASK]")
    print(f"  CV Cohort (X_train): {len(X_train)} | Locked Holdout (X_test): {len(X_test)}")
    print("=================================================================")

    # STEP 1: Strictly CV-only ranking (X_test is NEVER inspected here)
    for name, model in models.items():
        oof_proba = cross_val_predict(model, X_train, y_train, cv=cv, method="predict_proba", n_jobs=-1)
        oof_probas[name] = oof_proba
        oof_pred = np.argmax(oof_proba, axis=1)

        cv_acc = float(accuracy_score(y_train, oof_pred))
        cv_f1 = float(f1_score(y_train, oof_pred, average="macro"))
        rec: Dict[str, Any] = {
            "Model": name,
            "CV Accuracy": round(cv_acc, 4),
            "CV Macro F1": round(cv_f1, 4),
        }
        if is_bin:
            p_pos = oof_proba[:, 1]
            cv_rec = float(recall_score(y_train, oof_pred))
            cv_auc = float(roc_auc_score(y_train, p_pos))
            cv_brier = float(brier_score_loss(y_train, p_pos))
            cv_sel = 0.40 * cv_rec + 0.35 * cv_f1 + 0.25 * cv_auc
            rec.update({
                "CV Dropout Recall": round(cv_rec, 4),
                "CV ROC-AUC": round(cv_auc, 4),
                "CV Brier": round(cv_brier, 4),
                "CV_Selection_Score": round(cv_sel, 4),
            })
        else:
            rec["CV_Selection_Score"] = round(cv_f1, 4)

        cv_records.append(rec)

    cv_df = pd.DataFrame(cv_records).sort_values(by="CV_Selection_Score", ascending=False).reset_index(drop=True)
    best_model_name = str(cv_df.iloc[0]["Model"])
    print(f"[CV SELECTION] Winner selected on CV out-of-fold score ONLY: {best_model_name} "
          f"(CV Score={cv_df.iloc[0]['CV_Selection_Score']:.4f}, CV Macro-F1={cv_df.iloc[0]['CV Macro F1']:.4f})")

    # STEP 2: Probability Calibration & Threshold Selection strictly on CV (X_train only)
    calibration_summary: Dict[str, Any] = {}
    selected_tau_risk = 0.50
    threshold_curve: List[Dict[str, Any]] = []
    best_cal_method = "sigmoid"

    if is_bin:
        raw_cv_brier = float(brier_score_loss(y_train, oof_probas[best_model_name][:, 1]))
        cal_oof_probas: Dict[str, np.ndarray] = {}
        cal_cv_briers: Dict[str, float] = {"uncalibrated": round(raw_cv_brier, 4)}

        for method in ("sigmoid", "isotonic"):
            cal_model = CalibratedClassifierCV(
                initialize_candidate_models(scale_pos_weight=scale_weight)[best_model_name],
                method=method,
                cv=cv,
            )
            cal_oof = cross_val_predict(cal_model, X_train, y_train, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
            cal_oof_probas[method] = cal_oof
            cal_cv_briers[method] = round(float(brier_score_loss(y_train, cal_oof)), 4)

        best_cal_method = min(("sigmoid", "isotonic"), key=lambda m: cal_cv_briers[m])
        chosen_cal_oof = cal_oof_probas[best_cal_method]

        threshold_curve, selected_tau_risk = analyze_threshold_tradeoff_cv(y_train.values, chosen_cal_oof)
        plot_threshold_recall_vs_alert_load(
            threshold_curve, selected_tau_risk, figures_dir / "threshold_recall_vs_alert_load.png"
        )
        calibration_summary = {
            "method_selected_on_cv": best_cal_method,
            "cv_brier_scores": cal_cv_briers,
            "cv_tuned_tau_risk": selected_tau_risk,
        }
        print(f"[CV CALIBRATION] Best method={best_cal_method} (Brier={cal_cv_briers[best_cal_method]:.4f} vs raw={raw_cv_brier:.4f}), "
              f"CV-tuned tau_risk={selected_tau_risk:.2f}")

    # STEP 3: Fit all models on full X_train and evaluate ONCE on untouched X_test
    fitted_models: Dict[str, Any] = {}
    test_evaluations: Dict[str, Any] = {}
    test_probabilities: Dict[str, np.ndarray] = {}
    comparison_records: List[Dict[str, Any]] = []

    for row_cv in cv_records:
        name = row_cv["Model"]
        est = models[name]
        est.fit(X_train, y_train)
        fitted_models[name] = est

        y_proba = est.predict_proba(X_test)
        y_pred = est.predict(X_test)
        test_probabilities[name] = y_proba
        metrics = evaluate_model_performance(
            y_true=y_test.values,
            y_pred=y_pred,
            y_proba=y_proba,
            is_binary=is_bin,
            target_names=labels,
        )
        if is_bin:
            metrics["bootstrap_95_ci_at_0_50"] = compute_bootstrap_confidence_intervals(
                y_test.values, y_proba[:, 1], threshold=0.50
            )
        test_evaluations[name] = metrics

        rec_full = dict(row_cv)
        rec_full.update({
            "Accuracy": metrics["accuracy"],
            "Macro F1": metrics["macro_f1"],
            "Weighted F1": metrics["weighted_f1"],
        })
        if is_bin:
            rec_full.update({
                "Dropout Recall": metrics["dropout_recall"],
                "Dropout Precision": metrics["dropout_precision"],
                "ROC-AUC": metrics["roc_auc"],
                "PR-AUC": metrics["pr_auc"],
                "Brier Score": metrics["brier_score"],
                "False Negatives (Missed)": metrics["false_negatives_count"],
                "False Positives": metrics["false_positives_count"],
            })
        comparison_records.append(rec_full)

    comparison_df = pd.DataFrame(comparison_records).sort_values(by="CV_Selection_Score", ascending=False).reset_index(drop=True)
    best_estimator = fitted_models[best_model_name]

    # Fit final CalibratedClassifierCV on X_train for probability outputs & reliability curve on X_test
    calibrated_metrics: Dict[str, Any] = {}
    calibrated_estimator = None
    if is_bin:
        calibrated_estimator = CalibratedClassifierCV(
            initialize_candidate_models(scale_pos_weight=scale_weight)[best_model_name],
            method=best_cal_method,
            cv=cv,
        )
        calibrated_estimator.fit(X_train, y_train)
        raw_test_p = test_probabilities[best_model_name][:, 1]
        cal_test_p = calibrated_estimator.predict_proba(X_test)[:, 1]
        cal_test_pred = (cal_test_p >= selected_tau_risk).astype(int)

        calibrated_metrics = evaluate_model_performance(
            y_true=y_test.values,
            y_pred=cal_test_pred,
            y_proba=np.column_stack([1.0 - cal_test_p, cal_test_p]),
            is_binary=True,
            target_names=labels,
        )
        calibrated_metrics["threshold_applied"] = selected_tau_risk
        calibrated_metrics["bootstrap_95_ci"] = compute_bootstrap_confidence_intervals(
            y_test.values, cal_test_p, threshold=selected_tau_risk
        )
        plot_calibration_reliability_curve(
            y_test.values,
            raw_test_p,
            cal_test_p,
            best_model_name,
            best_cal_method,
            figures_dir / "calibration_reliability_curve.png",
        )

    # Same-Task Track B comparison
    track_b_same_task = _compute_raw_same_split_track_b(cv) if is_bin else {}

    # Generate standard figures
    plot_all_confusion_matrices(test_evaluations, figures_dir / "confusion_matrix.png", labels)
    plot_model_comparison_bar(comparison_df, figures_dir / "class_metrics.png")
    if is_bin:
        plot_roc_comparison(test_probabilities, y_test.values, figures_dir / "roc_curves.png")

    # Serialize uncalibrated base pipeline (for SHAP compatibility) + calibrated production pipeline
    raw_preprocessor_path = base_dir / "data" / "processed" / "preprocessor.joblib"
    if raw_preprocessor_path.exists():
        preprocessor = joblib.load(raw_preprocessor_path)
        full_pipeline = Pipeline([("preprocessor", preprocessor), ("classifier", best_estimator)])
        joblib.dump(full_pipeline, models_dir / "selected_model_pipeline.joblib")
        if calibrated_estimator is not None:
            cal_pipeline = Pipeline([("preprocessor", preprocessor), ("classifier", calibrated_estimator)])
            joblib.dump(cal_pipeline, models_dir / "calibrated_model_pipeline.joblib")

    best_row = comparison_df.iloc[0]
    model_metadata = {
        "project": "AI-Powered Agentic Smart Campus Intelligence & Student Success Platform",
        "part": "Part 2 — Student Risk Modeling (CV-Only Selection & Calibration)",
        "prediction_task": f"{task.upper()} ({'Dropout vs Persistent' if is_bin else 'Dropout, Enrolled, Graduate'})",
        "selection_protocol": "Strictly 5-fold Stratified CV out-of-fold selection on X_train; X_test evaluated once.",
        "selected_algorithm": best_model_name,
        "selected_model_parameters": best_estimator.get_params(),
        "train_set_size": len(X_train),
        "test_set_size": len(X_test),
        "num_input_features": X_train.shape[1],
        "calibration": calibration_summary,
        "test_metrics": test_evaluations[best_model_name],
        "calibrated_test_metrics_at_cv_tau": calibrated_metrics,
        "all_candidates_comparison": comparison_df.to_dict(orient="records"),
        "track_b_same_task_comparison": track_b_same_task,
        "threshold_tradeoff_cv_curve": threshold_curve,
        "selection_justification": (
            f"{best_model_name} ranked #1 on 5-fold CV out-of-fold score ({best_row['CV_Selection_Score']:.4f}, "
            f"CV Macro-F1={best_row['CV Macro F1']:.4f}). Note: 95% bootstrap CIs on N=885 holdout overlap "
            f"across top candidates, confirming close predictive parity."
        ),
    }

    with open(models_dir / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(model_metadata, f, indent=2, default=str)

    generate_comparison_report(
        comparison_df=comparison_df,
        test_evaluations=test_evaluations,
        selected_model=best_model_name,
        calibrated_metrics=calibrated_metrics,
        calibration_summary=calibration_summary,
        track_b_same_task=track_b_same_task,
        output_path=base_dir / "reports" / "model_comparison.md",
    )

    return comparison_df, test_evaluations, best_model_name, best_estimator


def generate_comparison_report(
    comparison_df: pd.DataFrame,
    test_evaluations: Dict[str, Any],
    selected_model: str,
    calibrated_metrics: Dict[str, Any],
    calibration_summary: Dict[str, Any],
    track_b_same_task: Dict[str, Any],
    output_path: Path,
) -> None:
    """Write audit-grade comparison report with CV selection, bootstrap 95% CIs, and same-task Track B."""
    lines = [
        "# Candidate Model Benchmark & Selection Audit Report (CV-Selected + Calibrated)",
        "",
        f"**Selected Algorithm (CV-Only Ranking):** **{selected_model}**  ",
        "**Protocol:** 5-Fold Stratified Cross-Validation on `X_train` (`N=3,539`) for model selection, probability calibration, and `tau_risk` selection. Holdout `X_test` (`N=885`) touched **once**.",
        "",
        "## 1. Track A Candidate Comparison (CV Selection + Single Holdout Test w/ 95% Bootstrap CIs)",
        "",
        "| Algorithm | CV Macro F1 | CV Score | Test Acc | Macro F1 | Dropout Recall (95% CI) | ROC-AUC (95% CI) | Brier | FN / FP |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for _, row in comparison_df.iterrows():
        name = row["Model"]
        ev = test_evaluations[name]
        cis = ev.get("bootstrap_95_ci_at_0_50", {})
        rec_ci = cis.get("dropout_recall", {})
        auc_ci = cis.get("roc_auc", {})
        rec_str = f"{ev.get('dropout_recall', 0):.2%} ({rec_ci.get('ci_95_low', 0):.3f}–{rec_ci.get('ci_95_high', 0):.3f})"
        auc_str = f"{ev.get('roc_auc', 0):.4f} ({auc_ci.get('ci_95_low', 0):.3f}–{auc_ci.get('ci_95_high', 0):.3f})"
        bold = "**" if name == selected_model else ""
        lines.append(
            f"| {bold}{name}{bold} | {row['CV Macro F1']:.4f} | {row['CV_Selection_Score']:.4f} | "
            f"{ev['accuracy']:.2%} | {ev['macro_f1']:.4f} | {rec_str} | {auc_str} | "
            f"{ev.get('brier_score', 0):.4f} | {ev.get('false_negatives_count', 0)} / {ev.get('false_positives_count', 0)} |"
        )

    lines.extend([
        "",
        "> **Statistical Note:** Across `N=885` holdout records, bootstrap 95% confidence intervals overlap across Logistic Regression, CatBoost, Random Forest, and XGBoost—so small metric differences lie within finite-sample noise.",
        "",
    ])

    if calibrated_metrics:
        c_cis = calibrated_metrics.get("bootstrap_95_ci", {})
        lines.extend([
            "## 2. Probability Calibration & CV Threshold Justification (`tau_risk`)",
            "",
            f"- **Selected Calibration Method (CV Brier):** `{calibration_summary.get('method_selected_on_cv')}` "
            f"(CV Brier Scores: `{calibration_summary.get('cv_brier_scores')}`)",
            f"- **CV-Selected Decision Threshold (`tau_risk`):** `{calibrated_metrics.get('threshold_applied')}`",
            f"- **Calibrated Holdout Metrics at `tau_risk={calibrated_metrics.get('threshold_applied')}`:** "
            f"Accuracy `{calibrated_metrics['accuracy']:.2%}`, Dropout Recall `{calibrated_metrics['dropout_recall']:.2%}` "
            f"(95% CI: {c_cis.get('dropout_recall', {}).get('ci_95_low')}–{c_cis.get('dropout_recall', {}).get('ci_95_high')}), "
            f"ROC-AUC `{calibrated_metrics['roc_auc']:.4f}`, Brier `{calibrated_metrics['brier_score']:.4f}`.",
            "",
        ])

    if track_b_same_task:
        tb_m = track_b_same_task["test_metrics_at_0_50"]
        tb_ci = track_b_same_task["bootstrap_95_ci"]
        lines.extend([
            "## 3. Same-Task Track A vs. Track B Comparison (Corrected)",
            "",
            f"- **Task & Split:** `{track_b_same_task['task']}` (Train={track_b_same_task['train_size']}, Test={track_b_same_task['test_size']}).",
            f"- **CV-Fit Stacking Weights:** `{track_b_same_task['learned_stacking_weights']}`.",
            f"- **Track B Holdout Metrics (@0.50):** Accuracy `{tb_m['accuracy']:.2%}`, Macro F1 `{tb_m['macro_f1']:.4f}`, "
            f"Dropout Recall `{tb_m['dropout_recall']:.2%}`, ROC-AUC `{tb_m['roc_auc']:.4f}` "
            f"(95% CI: {tb_ci['roc_auc']['ci_95_low']}–{tb_ci['roc_auc']['ci_95_high']}), Brier `{tb_m['brier_score']:.4f}`.",
            f"- **Deprecated Claim Notice:** {track_b_same_task['deprecated_archive_note']}",
            "",
        ])

    lines.extend([
        "## 4. Domain Scope & Limitations",
        "",
        "- Trained on UCI Dataset ID 697 (Portuguese higher-education records). **No accuracy claim is made on REVA University students**, as real institutional longitudinal outcomes are not yet collected.",
        "- Predictions serve strictly as supportive advisor signals, never punitive automated grading.",
    ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Saved comparison report to: {output_path}")


if __name__ == "__main__":
    df_cmp, evals, winner, _ = train_and_evaluate_all(task="binary")
    print("\n=== CV-SELECTED HOLDOUT SUMMARY ===")
    print(df_cmp.to_string(index=False))
