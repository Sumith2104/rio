"""
Algorithmic Fairness, Subgroup Gap Audit & Threshold Mitigation (PACD-RAG — P0-4 & P1-20)
=======================================================================================
Uses documented SYNTHETIC REVA-like data (`synthetic_campus_data.py`, labeled
`SYNTHETIC_DEMO_ONLY`) to train & evaluate a campus-feature logistic risk model on a
held-out labelled test split, then:
  1. Audits per-subgroup TPR (Equal Opportunity), FPR, and Selection Parity across
     gender, admission quota, and domicile.
  2. Applies Per-Group Equalized Opportunity Threshold Mitigation on validation and
     reports BEFORE vs AFTER TPR/FPR gaps and accuracy/alert-load trade-offs.
"""

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from platform_config import TAU_RISK
from synthetic_campus_data import generate_synthetic_campus_cohort, get_synthetic_metadata


FEATURE_COLS = [
    "attendance_pct",
    "ia1_score",
    "ia2_score",
    "assignment_score",
    "past_sgpa",
    "lms_engagement_score",
]


class FairnessAuditService:
    """Subgroup TPR/FPR gap audit + per-group threshold mitigation on synthetic campus data."""

    def __init__(self, decision_threshold: float = TAU_RISK):
        self.tau_risk = decision_threshold

    @staticmethod
    def _compute_group_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
        pos_mask = y_true == 1
        neg_mask = y_true == 0
        tp = int(np.sum((y_pred == 1) & pos_mask))
        fn = int(np.sum((y_pred == 0) & pos_mask))
        fp = int(np.sum((y_pred == 1) & neg_mask))
        tn = int(np.sum((y_pred == 0) & neg_mask))
        tpr = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        fpr = round(fp / (fp + tn), 4) if (fp + tn) > 0 else 0.0
        sel = round(float(np.mean(y_pred)), 4) if len(y_pred) > 0 else 0.0
        return {
            "count": int(len(y_true)),
            "at_risk_count": int(np.sum(pos_mask)),
            "tpr_recall": tpr,
            "fpr": fpr,
            "selection_rate": sel,
            "accuracy": round(float(np.mean(y_true == y_pred)), 4) if len(y_true) > 0 else 0.0,
        }

    def _audit_attribute(
        self, df_eval: pd.DataFrame, attr: str, preds: np.ndarray
    ) -> Dict[str, Any]:
        y_true = df_eval["at_risk_label"].to_numpy()
        groups: Dict[str, Dict[str, Any]] = {}
        tprs: List[float] = []
        fprs: List[float] = []
        sels: List[float] = []

        for g_val in sorted(df_eval[attr].unique()):
            mask = (df_eval[attr] == g_val).to_numpy()
            m = self._compute_group_metrics(y_true[mask], preds[mask])
            groups[str(g_val)] = m
            tprs.append(m["tpr_recall"])
            fprs.append(m["fpr"])
            sels.append(m["selection_rate"])

        tpr_gap = round(max(tprs) - min(tprs), 4) if tprs else 0.0
        fpr_gap = round(max(fprs) - min(fprs), 4) if fprs else 0.0
        max_sel = max(sels) if sels else 1e-6
        min_sel = min(sels) if sels else 0.0
        dir_ratio = round(min_sel / max_sel, 4) if max_sel > 0 else 1.0
        return {
            "attribute": attr,
            "subgroups": groups,
            "max_tpr_gap": tpr_gap,
            "max_fpr_gap": fpr_gap,
            "disparate_impact_ratio": dir_ratio,
            "eeoc_four_fifths_pass": dir_ratio >= 0.80,
        }

    def _fit_equal_opportunity_thresholds(
        self, val_df: pd.DataFrame, val_probs: np.ndarray, attr: str, target_tpr: float = 0.85
    ) -> Dict[str, float]:
        """Select per-group threshold on validation fold to equalize TPR around `target_tpr`."""
        y_val = val_df["at_risk_label"].to_numpy()
        group_thresholds: Dict[str, float] = {}
        candidates = np.linspace(0.20, 0.70, 51)
        for g_val in sorted(val_df[attr].unique()):
            mask = (val_df[attr] == g_val).to_numpy()
            yg = y_val[mask]
            pg = val_probs[mask]
            best_tau = self.tau_risk
            best_diff = 1e9
            for t in candidates:
                pred = (pg >= t).astype(int)
                tpr = self._compute_group_metrics(yg, pred)["tpr_recall"]
                diff = abs(tpr - target_tpr)
                if diff < best_diff:
                    best_diff = diff
                    best_tau = float(round(t, 3))
            group_thresholds[str(g_val)] = best_tau
        return group_thresholds

    def run_full_system_fairness_audit(self) -> Dict[str, Any]:
        """Train on synthetic train fold, evaluate holdout TPR/FPR gaps, and benchmark mitigation."""
        df = generate_synthetic_campus_cohort(n_samples=1000, seed=2026)
        train_df, test_df = train_test_split(df, test_size=0.30, stratify=df["at_risk_label"], random_state=42)
        tr_df, val_df = train_test_split(train_df, test_size=0.25, stratify=train_df["at_risk_label"], random_state=42)

        scaler = StandardScaler()
        x_tr = scaler.fit_transform(tr_df[FEATURE_COLS])
        x_val = scaler.transform(val_df[FEATURE_COLS])
        x_te = scaler.transform(test_df[FEATURE_COLS])

        clf = LogisticRegression(C=1.0, class_weight="balanced", random_state=42)
        clf.fit(x_tr, tr_df["at_risk_label"].to_numpy())

        val_probs = clf.predict_proba(x_val)[:, 1]
        test_probs = clf.predict_proba(x_te)[:, 1]
        y_test = test_df["at_risk_label"].to_numpy()

        # Baseline predictions at global threshold tau_risk
        base_preds = (test_probs >= self.tau_risk).astype(int)
        baseline_audits = {
            attr: self._audit_attribute(test_df, attr, base_preds)
            for attr in ("gender", "quota", "domicile")
        }

        # Mitigation: Equalized Opportunity per-group thresholds fit on validation for `quota`
        target_attr = "quota"
        target_tpr = 0.85
        per_group_taus = self._fit_equal_opportunity_thresholds(val_df, val_probs, target_attr, target_tpr=target_tpr)
        mitigated_preds = np.array([
            1 if test_probs[i] >= per_group_taus[str(test_df.iloc[i][target_attr])] else 0
            for i in range(len(test_df))
        ])
        mitigated_quota_audit = self._audit_attribute(test_df, target_attr, mitigated_preds)

        base_acc = round(float(accuracy_score(y_test, base_preds)), 4)
        mit_acc = round(float(accuracy_score(y_test, mitigated_preds)), 4)
        base_rec = round(float(recall_score(y_test, base_preds)), 4)
        mit_rec = round(float(recall_score(y_test, mitigated_preds)), 4)
        base_alert_load = round(float(np.mean(base_preds)) * 100.0, 2)
        mit_alert_load = round(float(np.mean(mitigated_preds)) * 100.0, 2)

        return {
            "audit_title": "Algorithmic Fairness & Equalized Opportunity Mitigation (Synthetic Campus Cohort)",
            "dataset_origin": "SYNTHETIC_DEMO_ONLY",
            "is_synthetic": True,
            "synthetic_provenance": get_synthetic_metadata(),
            "test_cohort_size": int(len(test_df)),
            "global_tau_risk": self.tau_risk,
            "baseline_audits_by_attribute": baseline_audits,
            "mitigation": {
                "method": "Per-Group Equalized Opportunity Threshold Calibration (fit on validation split)",
                "mitigated_attribute": target_attr,
                "target_tpr": target_tpr,
                "per_group_thresholds": per_group_taus,
                "before_quota_tpr_gap": baseline_audits[target_attr]["max_tpr_gap"],
                "after_quota_tpr_gap": mitigated_quota_audit["max_tpr_gap"],
                "before_quota_fpr_gap": baseline_audits[target_attr]["max_fpr_gap"],
                "after_quota_fpr_gap": mitigated_quota_audit["max_fpr_gap"],
                "mitigated_quota_audit": mitigated_quota_audit,
                "utility_tradeoff": {
                    "baseline_accuracy": base_acc,
                    "mitigated_accuracy": mit_acc,
                    "accuracy_delta": round(mit_acc - base_acc, 4),
                    "baseline_recall": base_rec,
                    "mitigated_recall": mit_rec,
                    "recall_delta": round(mit_rec - base_rec, 4),
                    "baseline_alert_load_pct": base_alert_load,
                    "mitigated_alert_load_pct": mit_alert_load,
                },
            },
        }


if __name__ == "__main__":
    import json

    svc = FairnessAuditService()
    print(json.dumps(svc.run_full_system_fairness_audit(), indent=2))
