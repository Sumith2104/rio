"""
Cold-Start Student Onboarding Estimator (k-NN over Synthetic Cohort — DEMO ONLY)
================================================================================
Notice (P0-4): Uses inverse-distance weighted k-NN (k=7) over a seeded synthetic
reference cohort — NOT a true Bayesian parametric prior or empirical REVA history.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd


class ColdStartBootstrapper:
    def __init__(self, k_neighbors: int = 7):
        self.k_neighbors = k_neighbors
        self.historical_cohort = self._initialize_synthetic_cohort()

    def _initialize_synthetic_cohort(self) -> pd.DataFrame:
        """Seed a synthetic pre-enrollment reference cohort (DEMO ONLY)."""
        rng = np.random.default_rng(101)
        n = 300
        twelfth_pct = np.clip(rng.normal(loc=76.0, scale=10.0, size=n), 45.0, 98.0)
        entrance_percentile = np.clip(rng.normal(loc=72.0, scale=14.0, size=n), 25.0, 99.5)
        math_proficiency_score = np.clip(
            (0.6 * twelfth_pct + 0.4 * entrance_percentile) + rng.normal(0, 5, size=n),
            30.0,
            100.0,
        )
        realized_sgpa = np.clip(
            0.045 * twelfth_pct + 0.035 * entrance_percentile + 0.02 * math_proficiency_score - 1.2 + rng.normal(0, 0.4, size=n),
            3.5,
            9.8,
        )
        realized_at_risk = (realized_sgpa < 6.75).astype(int)
        return pd.DataFrame({
            "twelfth_pct": twelfth_pct,
            "entrance_percentile": entrance_percentile,
            "math_proficiency": math_proficiency_score,
            "realized_sgpa": realized_sgpa,
            "realized_at_risk": realized_at_risk,
        })

    def predict_new_student_prior(
        self,
        student_srn: str,
        student_name: str,
        twelfth_marks_pct: float,
        entrance_exam_percentile: float,
        math_proficiency_score: float,
        admission_stream: str = "CSE (AI & ML)",
    ) -> Dict[str, Any]:
        """Estimate cold-start risk using inverse-distance k-NN (k=7) on synthetic peers."""
        query_vec = np.array([twelfth_marks_pct, entrance_exam_percentile, math_proficiency_score], dtype=float)
        matrix = self.historical_cohort[["twelfth_pct", "entrance_percentile", "math_proficiency"]].values
        means = matrix.mean(axis=0)
        stds = np.where(matrix.std(axis=0) == 0, 1.0, matrix.std(axis=0))

        norm_matrix = (matrix - means) / stds
        norm_query = (query_vec - means) / stds
        dists = np.linalg.norm(norm_matrix - norm_query, axis=1)
        nearest_indices = np.argsort(dists)[: self.k_neighbors]

        neighbors = self.historical_cohort.iloc[nearest_indices]
        neighbor_dists = dists[nearest_indices]
        weights = 1.0 / (neighbor_dists + 1e-4)
        weights /= weights.sum()

        weighted_knn_risk = float(np.sum(neighbors["realized_at_risk"].values * weights))
        expected_sgpa_mean = float(np.sum(neighbors["realized_sgpa"].values * weights))
        expected_sgpa_std = float(np.std(neighbors["realized_sgpa"].values))

        if weighted_knn_risk >= 0.50:
            category = "PRIOR_HIGH_RISK_ONBOARDING_BRIDGE_REQUIRED"
            onboarding_advice = "Assign Foundation Math and Coding Bridge Course during Orientation Week."
        elif weighted_knn_risk >= 0.30:
            category = "PRIOR_MODERATE_MONITOR"
            onboarding_advice = "Assign Peer Mentor and conduct Week-3 check-in."
        else:
            category = "PRIOR_LOW_RISK_ON_TRACK"
            onboarding_advice = "Eligible for Honors / Research Track Orientation."

        return {
            "student_srn": student_srn,
            "student_name": student_name,
            "admission_stream": admission_stream,
            "assessment_phase": "COLD_START_ONBOARDING (WEEKS 1-3)",
            "method": f"inverse_distance_knn_k{self.k_neighbors}",
            "data_source": "SYNTHETIC_DEMO_COHORT",
            "is_synthetic": True,
            "pre_admission_metrics": {
                "twelfth_board_pct": twelfth_marks_pct,
                "entrance_percentile": entrance_exam_percentile,
                "math_proficiency": math_proficiency_score,
            },
            "knn_prior_risk": round(weighted_knn_risk, 4),
            "expected_sgpa_range": {
                "mean": round(expected_sgpa_mean, 2),
                "lower_bound_95ci": round(max(3.0, expected_sgpa_mean - 1.96 * expected_sgpa_std), 2),
                "upper_bound_95ci": round(min(10.0, expected_sgpa_mean + 1.96 * expected_sgpa_std), 2),
            },
            "confidence_tier": f"SYNTHETIC_PEER_KNN (k={self.k_neighbors})",
            "onboarding_classification": category,
            "actionable_onboarding_recommendation": onboarding_advice,
            "synthetic_peers_summary": {
                "peer_count": self.k_neighbors,
                "synthetic_peer_risk_rate": f"{round(weighted_knn_risk * 100, 1)}%",
                "avg_synthetic_sgpa_in_cluster": round(expected_sgpa_mean, 2),
            },
        }
