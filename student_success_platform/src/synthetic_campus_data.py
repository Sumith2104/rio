"""
Synthetic Campus Cohort Generator (REVA-Like Academic Trajectories — DEMO ONLY)
==============================================================================
Explicitly addresses P0-3 (UCI 697 vs. REVA University domain mismatch).
Generates reproducible, clearly labeled SYNTHETIC student records with campus-native
features (attendance_pct, ia1_score, ia2_score, assignment_score, past_sgpa,
lms_engagement_score) and demographic attributes (gender, quota, domicile).

WARNING: This dataset is 100% SYNTHETIC. It MUST NEVER be reported as empirical
accuracy on real REVA University cohorts.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd


SYNTHETIC_GENERATION_ASSUMPTIONS = {
    "dataset_tag": "SYNTHETIC_DEMO_ONLY",
    "is_synthetic": True,
    "n_default": 600,
    "seed": 2026,
    "assumptions": [
        "Attendance follows clipped normal N(79, 11.5) over [35, 100]; <75% raises administrative/academic risk.",
        "IA-1 and IA-2 are scored out of 30 (mean ~18.5, std ~5.0); Assignment average out of 10.",
        "Past SGPA in [4.0, 9.8]; LMS engagement composite in [15, 100].",
        "Latent risk logit combines attendance deficit, IA/assignment shortfall, SGPA deficit, and LMS dormancy with stochastic noise N(0, 0.40).",
        "Subgroup demographic labels (gender, quota, domicile) carry ZERO intentional causal weight in the latent label generator."
    ],
}


def generate_synthetic_campus_cohort(n_samples: int = 600, seed: int = 2026) -> pd.DataFrame:
    """Generate a reproducible synthetic REVA-like student dataset clearly labeled synthetic."""
    rng = np.random.default_rng(seed)

    genders = rng.choice(["Female", "Male"], size=n_samples, p=[0.42, 0.58])
    quotas = rng.choice(["KCET_Merit", "COMEDK", "Management_Quota"], size=n_samples, p=[0.55, 0.25, 0.20])
    domiciles = rng.choice(["Urban", "Semi-Urban", "Rural"], size=n_samples, p=[0.60, 0.25, 0.15])

    attendance_pct = np.clip(rng.normal(loc=79.0, scale=11.5, size=n_samples), 35.0, 100.0)
    past_sgpa = np.clip(rng.normal(loc=7.4, scale=1.15, size=n_samples), 4.0, 9.8)

    # Correlate IA and assignment marks moderately with past SGPA + attendance
    ability_signal = (past_sgpa - 7.0) * 1.6 + (attendance_pct - 75.0) * 0.08
    ia1_score = np.clip(18.5 + ability_signal + rng.normal(0.0, 3.8, size=n_samples), 3.0, 30.0)
    ia2_score = np.clip(0.65 * ia1_score + 6.5 + rng.normal(0.0, 3.0, size=n_samples), 3.0, 30.0)
    assignment_score = np.clip(6.8 + 0.15 * ability_signal + rng.normal(0.0, 1.4, size=n_samples), 1.0, 10.0)
    lms_engagement = np.clip(58.0 + (attendance_pct - 75.0) * 0.8 + rng.normal(0.0, 12.0, size=n_samples), 10.0, 100.0)

    # Latent risk logit purely from academic/behavioral factors (zero demographic bias)
    latent = (
        (75.0 - attendance_pct) * 0.09
        + (16.5 - (ia1_score + ia2_score) / 2.0) * 0.22
        + (6.5 - assignment_score) * 0.25
        + (6.8 - past_sgpa) * 0.45
        + (55.0 - lms_engagement) * 0.025
        + rng.normal(0.0, 0.40, size=n_samples)
    )
    true_risk_prob = 1.0 / (1.0 + np.exp(-latent))
    at_risk_label = (true_risk_prob >= 0.50).astype(int)

    return pd.DataFrame({
        "srn": [f"SYN_R24_{i:04d}" for i in range(n_samples)],
        "gender": genders,
        "quota": quotas,
        "domicile": domiciles,
        "attendance_pct": np.round(attendance_pct, 2),
        "ia1_score": np.round(ia1_score, 2),
        "ia2_score": np.round(ia2_score, 2),
        "assignment_score": np.round(assignment_score, 2),
        "past_sgpa": np.round(past_sgpa, 2),
        "lms_engagement_score": np.round(lms_engagement, 2),
        "latent_risk_prob": np.round(true_risk_prob, 4),
        "at_risk_label": at_risk_label,
        "data_origin": "SYNTHETIC_DEMO_ONLY",
    })


def get_synthetic_metadata() -> Dict[str, Any]:
    """Return explicit synthetic dataset provenance and assumptions."""
    return dict(SYNTHETIC_GENERATION_ASSUMPTIONS)
