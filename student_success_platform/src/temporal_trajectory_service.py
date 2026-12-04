"""
Temporal Dynamics & OLS Trajectory Velocity Service (PACD-RAG)
==============================================================
Notice (P0-4): Models rolling weekly attendance velocity, IA mark deltas, and
assignment delay slopes using Ordinary Least Squares (OLS) linear trend heuristics.
No Conv-LSTM neural network is executed here; longitudinal lead-time figures
cited in literature (Chen et al., 2022) are NOT empirically verified on REVA data.
"""

from typing import Dict, Any, List, Optional
import numpy as np


class TemporalTrajectoryService:
    def __init__(self, window_size: int = 4):
        self.window_size = window_size

    def compute_linear_slope(self, values: List[float]) -> float:
        """Calculate ordinary least squares slope for a sequence of numeric values."""
        if len(values) < 2:
            return 0.0
        x = np.arange(len(values))
        y = np.array(values, dtype=float)
        cov = np.cov(x, y)[0, 1]
        var = np.var(x)
        if var == 0:
            return 0.0
        return float(cov / var)

    def analyze_student_trajectory(
        self,
        student_srn: str,
        weekly_attendance_series: List[float],
        ia_scores_series: List[float],
        weekly_assignment_delays: Optional[List[float]] = None,
    ) -> Dict[str, Any]:
        """Analyze temporal OLS trends across rolling weekly time-steps."""
        delays = weekly_assignment_delays or [0.0] * len(weekly_attendance_series)
        att_slope = self.compute_linear_slope(weekly_attendance_series)
        att_recent_avg = float(np.mean(weekly_attendance_series[-self.window_size:]))
        att_overall_avg = float(np.mean(weekly_attendance_series))

        ia_delta = 0.0
        if len(ia_scores_series) >= 2:
            ia_delta = float(ia_scores_series[-1] - ia_scores_series[-2])

        delay_slope = self.compute_linear_slope(delays)

        if att_slope < -2.5 and ia_delta < -2.0:
            trajectory_category = "RAPID_DECLINE"
            urgency = "CRITICAL_IMMEDIATE_INTERVENTION"
            narrative = "Downward OLS slope in attendance and IA mark delta over the rolling window."
        elif att_slope > 2.0 and ia_delta > 1.5:
            trajectory_category = "POSITIVE_RECOVERY"
            urgency = "LOW_MONITORING"
            narrative = "Positive attendance velocity and improving assessment score delta."
        elif att_recent_avg < 72.0 and att_slope <= 0.0:
            trajectory_category = "CHRONIC_STRUGGLE"
            urgency = "HIGH_STRUCTURED_REMEDIAL"
            narrative = "Persistently below the 75% attendance requirement without upward recovery."
        else:
            trajectory_category = "STABLE_PERFORMANCE"
            urgency = "NORMAL"
            narrative = "Trajectory displays statistical stability within nominal bounds."

        sequence_steps = [
            {
                "week": t + 1,
                "attendance_norm": round(weekly_attendance_series[t] / 100.0, 3),
                "delay_days": round(delays[t], 1),
                "snapshot_status": "ABSENT_SPIKE" if weekly_attendance_series[t] < 60.0 else "NOMINAL",
            }
            for t in range(len(weekly_attendance_series))
        ]

        return {
            "student_srn": student_srn,
            "method": "ols_linear_velocity_heuristic",
            "trajectory_category": trajectory_category,
            "urgency_level": urgency,
            "temporal_metrics": {
                "attendance_velocity_slope": round(att_slope, 3),
                "attendance_recent_4w_mean": round(att_recent_avg, 1),
                "attendance_overall_mean": round(att_overall_avg, 1),
                "ia_score_delta": round(ia_delta, 1),
                "submission_delay_trend_slope": round(delay_slope, 3),
            },
            "diagnostic_narrative": narrative,
            "sequence_window_length": len(weekly_attendance_series),
            "weekly_timeline": sequence_steps,
            "lead_time_note": "Unvalidated on institutional REVA outcomes; diagnostic trend heuristic only.",
        }
