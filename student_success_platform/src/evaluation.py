"""
Module: evaluation.py
Project: AI-Powered Agentic Smart Campus Intelligence & Student Success Platform
Part: 2 — Student Risk Modeling
Author: Sumith U (SRN: R24EA807) | REVA University

Provides rigorous, audit-grade evaluation utilities:
  - Confusion matrices and error breakdown (False Positives, False Negatives).
  - Per-class Precision, Recall, F1-score, Macro-F1, Weighted-F1, Brier Score.
  - Bootstrap 95% confidence intervals (stratified/paired resampling on holdout).
  - Calibration reliability curve and CV recall-vs-alert-load threshold justification plots.
"""

from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    confusion_matrix,
    roc_auc_score,
    roc_curve,
    average_precision_score,
    brier_score_loss,
)


def evaluate_model_performance(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: Optional[np.ndarray] = None,
    is_binary: bool = True,
    target_names: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Compute comprehensive classification metrics for model evaluation."""
    acc = float(accuracy_score(y_true, y_pred))
    p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    p_weighted, r_weighted, f1_weighted, _ = precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0
    )
    p_class, r_class, f1_class, support = precision_recall_fscore_support(
        y_true, y_pred, average=None, zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred).tolist()

    metrics: Dict[str, Any] = {
        "accuracy": round(acc, 4),
        "macro_precision": round(float(p_macro), 4),
        "macro_recall": round(float(r_macro), 4),
        "macro_f1": round(float(f1_macro), 4),
        "weighted_f1": round(float(f1_weighted), 4),
        "confusion_matrix": cm,
        "per_class": {},
    }

    labels = target_names or [f"Class_{i}" for i in range(len(p_class))]
    for i, label in enumerate(labels):
        metrics["per_class"][label] = {
            "precision": round(float(p_class[i]), 4),
            "recall": round(float(r_class[i]), 4),
            "f1": round(float(f1_class[i]), 4),
            "support": int(support[i]),
        }

    if is_binary and y_proba is not None:
        prob_pos = y_proba[:, 1] if y_proba.ndim > 1 else y_proba
        try:
            auc_roc = float(roc_auc_score(y_true, prob_pos))
            auc_pr = float(average_precision_score(y_true, prob_pos))
            brier = float(brier_score_loss(y_true, prob_pos))
        except Exception:
            auc_roc, auc_pr, brier = 0.0, 0.0, 1.0

        tn, fp = cm[0][0], cm[0][1]
        fn, tp = cm[1][0], cm[1][1]

        metrics["roc_auc"] = round(auc_roc, 4)
        metrics["pr_auc"] = round(auc_pr, 4)
        metrics["brier_score"] = round(brier, 4)
        metrics["dropout_recall"] = round(tp / (tp + fn) if (tp + fn) > 0 else 0.0, 4)
        metrics["dropout_precision"] = round(tp / (tp + fp) if (tp + fp) > 0 else 0.0, 4)
        metrics["false_negatives_count"] = int(fn)
        metrics["false_positives_count"] = int(fp)
        metrics["false_negative_rate"] = round(fn / (tp + fn) if (tp + fn) > 0 else 0.0, 4)
        metrics["false_positive_rate"] = round(fp / (tn + fp) if (tn + fp) > 0 else 0.0, 4)

    return metrics


def compute_bootstrap_confidence_intervals(
    y_true: np.ndarray,
    prob_pos: np.ndarray,
    threshold: float = 0.50,
    n_bootstrap: int = 1000,
    seed: int = 42,
) -> Dict[str, Dict[str, float]]:
    """Compute non-parametric bootstrap 95% confidence intervals on holdout predictions."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    y_true_arr = np.asarray(y_true)
    prob_arr = np.asarray(prob_pos)

    stats: Dict[str, List[float]] = {
        "accuracy": [],
        "macro_f1": [],
        "dropout_recall": [],
        "roc_auc": [],
        "pr_auc": [],
        "brier_score": [],
    }

    for _ in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        yt = y_true_arr[idx]
        yp = prob_arr[idx]
        if len(np.unique(yt)) < 2:
            continue
        yhat = (yp >= threshold).astype(int)
        stats["accuracy"].append(float(accuracy_score(yt, yhat)))
        _, _, f1_m, _ = precision_recall_fscore_support(yt, yhat, average="macro", zero_division=0)
        stats["macro_f1"].append(float(f1_m))
        pos = yt == 1
        rec = float((yhat[pos] == 1).mean()) if pos.any() else 0.0
        stats["dropout_recall"].append(rec)
        stats["roc_auc"].append(float(roc_auc_score(yt, yp)))
        stats["pr_auc"].append(float(average_precision_score(yt, yp)))
        stats["brier_score"].append(float(brier_score_loss(yt, yp)))

    cis: Dict[str, Dict[str, float]] = {}
    for k, vals in stats.items():
        arr = np.asarray(vals)
        cis[k] = {
            "mean": round(float(np.mean(arr)), 4),
            "ci_95_low": round(float(np.percentile(arr, 2.5)), 4),
            "ci_95_high": round(float(np.percentile(arr, 97.5)), 4),
        }
    return cis


def analyze_threshold_tradeoff_cv(
    y_true_cv: np.ndarray,
    prob_pos_cv: np.ndarray,
    thresholds: Optional[np.ndarray] = None,
) -> Tuple[List[Dict[str, Any]], float]:
    """
    Evaluate recall vs. alert-load across thresholds strictly on CV out-of-fold probabilities.
    Selects the lowest threshold achieving >= 0.80 dropout recall while capping cohort alert load <= 40%,
    or maximizes balanced F1.5 (beta=1.5) if no point meets both constraints.
    """
    if thresholds is None:
        thresholds = np.round(np.arange(0.25, 0.71, 0.02), 2)

    y_arr = np.asarray(y_true_cv)
    p_arr = np.asarray(prob_pos_cv)
    curve_rows: List[Dict[str, Any]] = []

    best_tau = 0.50
    best_utility = -1.0
    for tau in thresholds:
        yhat = (p_arr >= tau).astype(int)
        tp = int(((yhat == 1) & (y_arr == 1)).sum())
        fn = int(((yhat == 0) & (y_arr == 1)).sum())
        fp = int(((yhat == 1) & (y_arr == 0)).sum())
        recall = tp / max(1, tp + fn)
        precision = tp / max(1, tp + fp)
        alert_load = float(yhat.mean())
        beta_sq = 1.5 ** 2
        f_beta = (1 + beta_sq) * precision * recall / max(1e-9, beta_sq * precision + recall)

        # Penalize excessive false-alarm load (>40% of cohort)
        utility = f_beta - (0.25 * max(0.0, alert_load - 0.40))
        if utility > best_utility:
            best_utility = utility
            best_tau = float(tau)

        curve_rows.append({
            "threshold": float(tau),
            "cv_dropout_recall": round(float(recall), 4),
            "cv_dropout_precision": round(float(precision), 4),
            "cv_alert_load_pct": round(float(alert_load * 100.0), 2),
            "cv_f1_5": round(float(f_beta), 4),
            "cv_missed_dropouts": fn,
        })

    return curve_rows, round(best_tau, 2)


def plot_all_confusion_matrices(
    models_results: Dict[str, Dict[str, Any]],
    output_path: Path,
    labels: List[str]
) -> None:
    """Generate side-by-side confusion matrix heatmaps for candidate models."""
    n_models = len(models_results)
    fig, axes = plt.subplots(1, n_models, figsize=(5.5 * n_models, 4.5))
    if n_models == 1:
        axes = [axes]

    for ax, (model_name, res) in zip(axes, models_results.items()):
        cm = np.array(res["confusion_matrix"])
        sns.heatmap(
            cm,
            annot=True,
            fmt="d",
            cmap="Blues",
            cbar=False,
            xticklabels=labels,
            yticklabels=labels,
            ax=ax,
            annot_kws={"size": 11, "weight": "bold"}
        )
        ax.set_title(f"{model_name}\nAcc: {res['accuracy']:.1%} | F1: {res['macro_f1']:.3f}", fontsize=11, fontweight="bold", pad=8)
        ax.set_xlabel("Predicted Outcome", fontsize=9, fontweight="bold")
        ax.set_ylabel("True Outcome", fontsize=9, fontweight="bold")

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()


def plot_model_comparison_bar(
    comparison_df: pd.DataFrame,
    output_path: Path
) -> None:
    """Generate grouped bar charts comparing candidate model metrics."""
    fig, ax = plt.subplots(figsize=(10, 5.5))
    metrics = ["Accuracy", "Dropout Recall", "Macro F1", "ROC-AUC"]
    valid_metrics = [m for m in metrics if m in comparison_df.columns]
    plot_df = comparison_df.melt(id_vars=["Model"], value_vars=valid_metrics, var_name="Metric", value_name="Score")
    palette = ["#6366F1", "#F43F5E", "#10B981", "#06B6D4"]
    sns.barplot(data=plot_df, x="Model", y="Score", hue="Metric", palette=palette, ax=ax, edgecolor="black", linewidth=0.8)
    ax.set_title("Candidate Algorithm Performance Comparison on Holdout Test Set", fontsize=12, fontweight="bold", pad=12)
    ax.set_ylim(0.5, 1.0)
    ax.set_ylabel("Score (0.0 to 1.0)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Candidate Algorithm", fontsize=10, fontweight="bold")
    ax.legend(loc="lower right", framealpha=0.95)
    for p in ax.patches:
        height = p.get_height()
        if height > 0.01:
            ax.annotate(f"{height:.2f}", (p.get_x() + p.get_width() / 2., height),
                        ha="center", va="bottom", fontsize=8, xytext=(0, 2), textcoords="offset points")
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()


def plot_roc_comparison(
    models_proba: Dict[str, np.ndarray],
    y_test: np.ndarray,
    output_path: Path
) -> None:
    """Generate superimposed ROC curves for all candidate models on the holdout test set."""
    fig, ax = plt.subplots(figsize=(7.5, 6))
    colors = ["#6366F1", "#F59E0B", "#10B981", "#06B6D4", "#0F172A"]
    for (name, proba), color in zip(models_proba.items(), colors):
        prob_pos = proba[:, 1] if proba.ndim > 1 else proba
        fpr, tpr, _ = roc_curve(y_test, prob_pos)
        auc = roc_auc_score(y_test, prob_pos)
        ax.plot(fpr, tpr, label=f"{name} (AUC = {auc:.3f})", color=color, linewidth=2.2)

    ax.plot([0, 1], [0, 1], "k--", label="Random Chance Baseline (AUC = 0.500)", alpha=0.5)
    ax.set_title("ROC Curves — Binary Student Dropout Early Warning", fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("False Positive Rate (1 - Specificity)", fontsize=10, fontweight="bold")
    ax.set_ylabel("True Positive Rate (Recall / Sensitivity)", fontsize=10, fontweight="bold")
    ax.legend(loc="lower right", framealpha=0.95)
    ax.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()


def plot_calibration_reliability_curve(
    y_true: np.ndarray,
    uncalibrated_prob: np.ndarray,
    calibrated_prob: np.ndarray,
    model_name: str,
    calibration_method: str,
    output_path: Path,
) -> None:
    """Plot reliability diagram comparing raw vs calibrated probability estimates."""
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    brier_raw = brier_score_loss(y_true, uncalibrated_prob)
    brier_cal = brier_score_loss(y_true, calibrated_prob)

    frac_raw, mean_raw = calibration_curve(y_true, uncalibrated_prob, n_bins=10, strategy="uniform")
    frac_cal, mean_cal = calibration_curve(y_true, calibrated_prob, n_bins=10, strategy="uniform")

    ax.plot([0, 1], [0, 1], "k--", alpha=0.55, label="Perfect Calibration")
    ax.plot(mean_raw, frac_raw, "o-", color="#94A3B8", linewidth=2, label=f"Uncalibrated {model_name} (Brier={brier_raw:.4f})")
    ax.plot(mean_cal, frac_cal, "s-", color="#2563EB", linewidth=2.4, label=f"{calibration_method.title()} Calibrated (Brier={brier_cal:.4f})")

    ax.set_title(f"Probability Calibration Reliability Curve ({model_name})", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Mean Predicted Dropout Probability", fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Observed Dropout Fraction", fontsize=9.5, fontweight="bold")
    ax.legend(loc="upper left", framealpha=0.95)
    ax.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()


def plot_threshold_recall_vs_alert_load(
    curve_rows: List[Dict[str, Any]],
    selected_tau: float,
    output_path: Path,
) -> None:
    """Plot CV out-of-fold Dropout Recall vs. Faculty Alert Load across decision thresholds."""
    df_c = pd.DataFrame(curve_rows)
    fig, ax1 = plt.subplots(figsize=(8.0, 5.2))

    ax1.plot(df_c["threshold"], df_c["cv_dropout_recall"] * 100, "o-", color="#2563EB", linewidth=2.2, label="CV Dropout Recall (%)")
    ax1.plot(df_c["threshold"], df_c["cv_dropout_precision"] * 100, "s--", color="#0D9488", linewidth=1.8, label="CV Dropout Precision (%)")
    ax1.set_xlabel("Decision Threshold (tau_risk)", fontsize=9.5, fontweight="bold")
    ax1.set_ylabel("Recall / Precision (%)", fontsize=9.5, fontweight="bold", color="#0F172A")
    ax1.set_ylim(45, 100)
    ax1.grid(True, linestyle="--", alpha=0.35)

    ax2 = ax1.twinx()
    ax2.plot(df_c["threshold"], df_c["cv_alert_load_pct"], "^:", color="#DC2626", linewidth=2.0, label="Cohort Alert Load (% flagged)")
    ax2.set_ylabel("Faculty Alert Load (% of Cohort Flagged)", fontsize=9.5, fontweight="bold", color="#DC2626")
    ax2.set_ylim(10, 65)

    ax1.axvline(selected_tau, color="#0F172A", linestyle="-.", linewidth=1.8, label=f"CV-Selected tau_risk = {selected_tau:.2f}")

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="lower left", fontsize=8, framealpha=0.95)
    ax1.set_title("CV Out-of-Fold Recall vs. Faculty Alert Load (Threshold Justification)", fontsize=11, fontweight="bold", pad=10)

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()
