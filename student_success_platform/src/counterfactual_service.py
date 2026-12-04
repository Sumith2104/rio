"""
Actionable Counterfactual Recourse & What-If Engine (DiCE-Inspired Grid Search)
==============================================================================
Notice (P0-3 & P0-4): Implements a custom constrained L2 25x25 grid search over
actionable (Attendance x IA-2) coordinates using a calibrated logistic heuristic
proxy — NOT the external `dice-ml` library or real REVA cohort regression.
"""

from typing import Dict, Any
import numpy as np

from platform_config import TAU_RISK


class CounterfactualRecourseEngine:
    def __init__(self, decision_threshold: float = TAU_RISK):
        self.tau_risk = decision_threshold
        self.decision_threshold = decision_threshold  # Backward compatibility alias
        self.weights = {
            "attendance": 0.38,
            "ia1_marks": 0.24,
            "ia2_marks": 0.26,
            "past_sgpa": 0.12,
        }

    def compute_risk_probability(self, attendance: float, ia1: float, ia2: float, past_sgpa: float) -> float:
        """Campus heuristic risk score over attendance, IA marks, and past SGPA."""
        att_penalty = max(0.0, (85.0 - attendance) / 85.0) * 3.6
        ia_avg = (ia1 + ia2) / 2.0
        ia_penalty = max(0.0, (20.0 - ia_avg) / 20.0) * 3.8
        sgpa_penalty = max(0.0, (8.0 - past_sgpa) / 8.0) * 1.5
        latent_risk = att_penalty + ia_penalty + sgpa_penalty - 1.45
        prob = 1.0 / (1.0 + np.exp(-latent_risk))
        return float(np.clip(prob, 0.02, 0.98))

    def generate_recourse_pathways(
        self,
        student_srn: str,
        current_attendance: float,
        current_ia1: float,
        current_ia2: float,
        past_sgpa: float,
        max_possible_attendance: float = 95.0,
        max_possible_ia2: float = 25.0,
    ) -> Dict[str, Any]:
        """Solve minimal weighted-L2 counterfactual shifts over actionable Attendance x IA-2."""
        current_prob = self.compute_risk_probability(current_attendance, current_ia1, current_ia2, past_sgpa)
        is_currently_at_risk = current_prob >= self.tau_risk

        if not is_currently_at_risk:
            return {
                "student_srn": student_srn,
                "status": "ALREADY_SAFE",
                "method": "dice_inspired_25x25_grid_heuristic",
                "is_synthetic_proxy": True,
                "current_risk_probability": round(current_prob, 4),
                "tau_risk": self.tau_risk,
                "message": "Student is already below tau_risk under the campus heuristic score.",
                "pathways": [],
            }

        target_risk = max(0.05, self.tau_risk - 0.05)
        candidates = []
        att_steps = np.linspace(current_attendance, max_possible_attendance, num=25)
        ia2_steps = np.linspace(max(current_ia2, 5.0), max_possible_ia2, num=25)

        for att in att_steps:
            for ia2 in ia2_steps:
                sim_prob = self.compute_risk_probability(att, current_ia1, ia2, past_sgpa)
                if sim_prob <= target_risk:
                    delta_att = (att - current_attendance) / 20.0
                    delta_ia2 = (ia2 - current_ia2) / 10.0
                    cost = np.sqrt(delta_att**2 + delta_ia2**2)
                    candidates.append({
                        "attendance": round(float(att), 1),
                        "ia2_marks": round(float(ia2), 1),
                        "simulated_risk_prob": round(float(sim_prob), 4),
                        "cost": float(cost),
                        "att_delta": round(float(att - current_attendance), 1),
                        "ia2_delta": round(float(ia2 - current_ia2), 1),
                    })

        candidates.sort(key=lambda x: x["cost"])
        p1 = candidates[0] if candidates else None
        p2 = sorted(candidates, key=lambda x: (x["ia2_delta"], -x["att_delta"]))[0] if candidates else None
        p3 = sorted(candidates, key=lambda x: (x["att_delta"], -x["ia2_delta"]))[0] if candidates else None

        pathways = []
        if p1:
            pathways.append({
                "pathway_name": "Balanced Recourse (Optimal Heuristic Effort)",
                "target_attendance": p1["attendance"],
                "target_ia2_marks": p1["ia2_marks"],
                "attendance_delta": f"+{p1['att_delta']}%",
                "ia2_delta": f"+{p1['ia2_delta']} marks",
                "simulated_risk": p1["simulated_risk_prob"],
                "transition": "AT_RISK -> SAFE (SIMULATED)",
                "remedial_actions": [
                    f"Attend next {int(np.ceil(p1['att_delta'] * 0.4))} consecutive lecture hours.",
                    f"Complete targeted drills aiming for +{p1['ia2_delta']} marks in IA2.",
                ],
            })
        if p2 and p2 != p1:
            pathways.append({
                "pathway_name": "Attendance-Driven Pathway",
                "target_attendance": p2["attendance"],
                "target_ia2_marks": p2["ia2_marks"],
                "attendance_delta": f"+{p2['att_delta']}%",
                "ia2_delta": f"+{p2['ia2_delta']} marks",
                "simulated_risk": p2["simulated_risk_prob"],
                "transition": "AT_RISK -> SAFE (SIMULATED)",
                "remedial_actions": [
                    f"Prioritize classroom presence to reach {p2['attendance']}%.",
                    f"Moderate IA2 target score of {p2['ia2_marks']}/25.",
                ],
            })
        if p3 and p3 not in [p1, p2]:
            pathways.append({
                "pathway_name": "Academic Mastery Pathway",
                "target_attendance": p3["attendance"],
                "target_ia2_marks": p3["ia2_marks"],
                "attendance_delta": f"+{p3['att_delta']}%",
                "ia2_delta": f"+{p3['ia2_delta']} marks",
                "simulated_risk": p3["simulated_risk_prob"],
                "transition": "AT_RISK -> SAFE (SIMULATED)",
                "remedial_actions": [
                    f"Target {p3['ia2_marks']}/25 on IA2 through prerequisite remedial drills.",
                    f"Improve attendance by +{p3['att_delta']}%.",
                ],
            })

        return {
            "student_srn": student_srn,
            "status": "AT_RISK_ACTIONABLE_RECOURSE_AVAILABLE" if pathways else "NO_FEASIBLE_PATHWAY_IN_BOUNDS",
            "method": "dice_inspired_25x25_grid_heuristic",
            "is_synthetic_proxy": True,
            "current_state": {
                "attendance": current_attendance,
                "ia1_marks": current_ia1,
                "ia2_marks": current_ia2,
                "past_sgpa": past_sgpa,
                "current_risk_prob": round(current_prob, 4),
                "is_at_risk": True,
            },
            "tau_risk": self.tau_risk,
            "target_safety_probability": round(target_risk, 4),
            "feasible_pathways_count": len(pathways),
            "pathways": pathways,
        }
