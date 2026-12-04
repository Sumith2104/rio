"""
3-Way Academic Trajectory & Remedial Recovery Prediction Engine
===============================================================
Clarifies domain separation (P0-3 & P0-7):
  - Uses Path(__file__)-relative model resolution (zero hardcoded Windows paths).
  - Loads UCI-trained CatBoost weights + documented campus heuristic adapter
    assumptions from `platform_config.CAMPUS_HEURISTIC_CONFIG`.
  - Explicitly labels outputs as heuristic/adapter projections rather than
    empirically validated REVA longitudinal accuracy.
"""

from pathlib import Path
import sys
import joblib
import pandas as pd
from catboost import CatBoostClassifier

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "student_success_platform" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from platform_config import CAMPUS_HEURISTIC_CONFIG, DEFAULT_MODELS_DIR  # noqa: E402


class AcademicRecoveryPredictor:
    """Projects Safe / Recoverable / Critical Deficit trajectories via UCI adapter + campus rules."""

    def __init__(self, models_dir=None):
        resolved_dir = Path(models_dir) if models_dir else DEFAULT_MODELS_DIR
        self.models_dir = str(resolved_dir)
        self.meta = joblib.load(resolved_dir / "ensemble_metadata.pkl")
        self.m4 = CatBoostClassifier()
        self.m4.load_model(str(resolved_dir / "model_4_champion_catboost.cbm"))
        self.cfg = CAMPUS_HEURISTIC_CONFIG

    def evaluate_student_trajectory(
        self,
        student_name: str,
        current_attendance: float,
        ia1_marks: float,
        ia2_marks: float,
        total_enrolled_credits: int = 6,
        currently_approved_credits: int = 3,
        past_sgpa: float = 6.8,
        total_classes_held: int = 40,
        remaining_classes: int = 20,
    ):
        """
        Compute current pass proxy probability, maximum mathematically achievable attendance,
        and simulated post-remedial pass probability using configured heuristic constants.
        """
        features = {
            "Marital Status": 1, "Application mode": 1, "Application order": 1, "Course": 9500,
            "Daytime/evening attendance": 1, "Previous qualification": 1, "Previous qualification (grade)": 140.0,
            "Nacionality": 1, "Mother's qualification": 1, "Father's qualification": 1,
            "Mother's occupation": 3, "Father's occupation": 3, "Admission grade": max(100.0, past_sgpa * 16.0),
            "Displaced": 0, "Educational special needs": 0, "Debtor": 0, "Tuition fees up to date": 1,
            "Gender": 0, "Scholarship holder": 0, "Age at enrollment": 19, "International": 0,
            "Curricular units 1st sem (credited)": 0, "Curricular units 1st sem (enrolled)": total_enrolled_credits,
            "Curricular units 1st sem (evaluations)": total_enrolled_credits, "Curricular units 1st sem (approved)": currently_approved_credits,
            "Curricular units 1st sem (grade)": (ia1_marks / 30.0) * 20.0, "Curricular units 1st sem (without evaluations)": 0,
            "Curricular units 2nd sem (credited)": 0, "Curricular units 2nd sem (enrolled)": total_enrolled_credits,
            "Curricular units 2nd sem (evaluations)": total_enrolled_credits, "Curricular units 2nd sem (approved)": currently_approved_credits,
            "Curricular units 2nd sem (grade)": (ia2_marks / 30.0) * 20.0, "Curricular units 2nd sem (without evaluations)": 0,
            "Unemployment rate": 10.8, "Inflation rate": 1.4, "GDP": 1.74,
        }
        for col in self.meta["all_cols"]:
            if col not in features:
                features[col] = 0.0

        features["total_approved"] = currently_approved_credits * 2
        features["total_enrolled"] = total_enrolled_credits * 2
        features["approval_ratio"] = (currently_approved_credits * 2) / max(1, total_enrolled_credits * 2)
        features["grade_avg"] = ((ia1_marks + ia2_marks) / 60.0) * 20.0
        features["approved_deficit"] = max(0, features["total_enrolled"] - features["total_approved"])

        df_base = pd.DataFrame([features])
        prob_pass_current = float(self.m4.predict_proba(df_base[self.meta["all_cols"]])[:, 1][0])

        extra_hrs = self.cfg["remedial_extra_lecture_hours"]
        attended_classes = (current_attendance / 100.0) * total_classes_held
        max_possible_attended = attended_classes + remaining_classes + extra_hrs
        max_achievable_attendance = min(
            100.0,
            (max_possible_attended / max(1, total_classes_held + remaining_classes + extra_hrs)) * 100.0,
        )

        boost_marks = self.cfg["remedial_ia2_boost_marks"]
        credit_rec = self.cfg["remedial_credit_recovery"]
        simulated_remedial_ia2 = min(25.0, ia2_marks + boost_marks)
        features_recovered = features.copy()
        features_recovered["Curricular units 2nd sem (approved)"] = min(
            total_enrolled_credits, currently_approved_credits + credit_rec
        )
        features_recovered["total_approved"] = (
            features_recovered["Curricular units 1st sem (approved)"]
            + features_recovered["Curricular units 2nd sem (approved)"]
        )
        features_recovered["approval_ratio"] = features_recovered["total_approved"] / max(1, features_recovered["total_enrolled"])
        features_recovered["approved_deficit"] = max(0, features_recovered["total_enrolled"] - features_recovered["total_approved"])
        features_recovered["Curricular units 2nd sem (grade)"] = (simulated_remedial_ia2 / 25.0) * 20.0
        features_recovered["grade_avg"] = ((ia1_marks + simulated_remedial_ia2) / 50.0) * 20.0

        df_rec = pd.DataFrame([features_recovered])
        prob_pass_recovered = float(self.m4.predict_proba(df_rec[self.meta["all_cols"]])[:, 1][0])

        min_att = self.cfg["min_attendance_pct"]
        attendance_is_recoverable = max_achievable_attendance >= min_att

        if prob_pass_current >= self.cfg["safe_pass_prob_cutoff"] and current_attendance >= min_att:
            category = "GUARANTEED PASS (SAFE ZONE — HEURISTIC)"
            action_plan = "Maintain current momentum. No mandatory remedial sessions required."
            status_code = "SAFE"
        elif (prob_pass_recovered >= self.cfg["recoverable_pass_prob_cutoff"]) and attendance_is_recoverable:
            category = "RECOVERABLE (CAN PASS WITH REMEDIAL + ATTENDANCE — SIMULATED)"
            action_plan = (
                f"Projected fail without action ({prob_pass_current*100:.1f}% UCI-adapter pass proxy).\n"
                f"-> ACTION REQUIRED: Attend all remaining {remaining_classes} lectures to reach {max_achievable_attendance:.1f}% attendance.\n"
                f"-> MANDATORY REMEDIAL: Complete remedial drills (assumed +{boost_marks} IA-2 shift to {simulated_remedial_ia2:.1f}/25).\n"
                f"-> SIMULATED RESULT: Pass proxy climbs to {prob_pass_recovered*100:.1f}%."
            )
            status_code = "RECOVERABLE"
        else:
            category = "CRITICAL AT-RISK (ATTENDANCE SHORTAGE)"
            action_plan = (
                f"Attendance is mathematically capped at {max_achievable_attendance:.1f}% (below {min_att:.0f}% mandate).\n"
                f"-> Requires immediate HOD/Dean Medical or Academic Condonation review."
            )
            status_code = "CRITICAL_DEFICIT"

        return {
            "student_name": student_name,
            "category": category,
            "status_code": status_code,
            "current_pass_prob": round(prob_pass_current * 100, 1),
            "remedial_pass_prob": round(prob_pass_recovered * 100, 1),
            "current_attendance": current_attendance,
            "max_achievable_attendance": round(max_achievable_attendance, 1),
            "action_plan": action_plan,
            "model_domain": "campus_heuristic_uci_adapter",
            "is_synthetic_simulation": True,
            "assumptions_used": {
                "remedial_ia2_boost_marks": boost_marks,
                "remedial_credit_recovery": credit_rec,
                "min_attendance_pct": min_att,
            },
        }
