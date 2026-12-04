"""
Idempotent Synthetic Demo Seeder for PACD-RAG (Feature F10)
===========================================================
Populates clearly labeled synthetic state (`SYNTHETIC_DEMO_ONLY`) in LocalStateStore
so first-run Docker / local demos immediately demonstrate:
  - F1/F2: Curriculum DAG Heatmap + BKT concept mastery priors
  - F3: Closed-loop mentor intervention baseline + rescored delta row
  - P0-10: Explicit DPDP Act 2023 opt-in consent record

Does NOT claim empirical metrics on real REVA University students.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "student_success_platform" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from local_state_store import LocalStateStore, state_store as default_state_store


def seed_demo(store: Optional[LocalStateStore] = None) -> Dict[str, Any]:
    """Seed idempotent SYNTHETIC_DEMO_ONLY records into SQLite WAL state."""
    target_store = store or default_state_store
    now_iso = datetime.now(timezone.utc).isoformat()
    course_id = "AIML-401"

    demo_profiles = {
        "R24EA807": [
            ("MATH_PARTIAL_DERIV", 0.78, True),
            ("MATH_CHAIN_RULE", 0.42, False),
            ("ML_GRADIENT_DESCENT", 0.64, True),
            ("DL_BACKPROP", 0.35, False),
            ("DL_OPTIMIZATION_ADAM", 0.49, False),
        ],
        "R24EA818": [
            ("MATH_PARTIAL_DERIV", 0.38, False),
            ("MATH_CHAIN_RULE", 0.31, False),
            ("ML_GRADIENT_DESCENT", 0.46, False),
            ("DL_BACKPROP", 0.29, False),
        ],
    }

    bkt_seeded = 0
    for srn, concepts in demo_profiles.items():
        target_store.set_privacy_consent(srn, ai_tutor_consent=True, analytics_consent=True, updated_at=now_iso)
        existing_map = target_store.get_bkt_mastery_map(srn, course_id)
        for cid, p_m, is_ok in concepts:
            if cid not in existing_map:
                target_store.upsert_bkt_mastery(srn, course_id, cid, p_m, is_ok, now_iso)
                bkt_seeded += 1

    existing_outcomes = target_store.list_intervention_outcomes()
    existing_markers = {(o.get("srn"), o.get("intervention_type")) for o in existing_outcomes}
    interventions_seeded = 0

    if ("R24EA818", "SYNTHETIC_DEMO_REMEDIAL_COACHING") not in existing_markers:
        oid1 = target_store.record_intervention_baseline(
            srn="R24EA818",
            course_id=course_id,
            faculty_id="FAC-001",
            intervention_type="SYNTHETIC_DEMO_REMEDIAL_COACHING",
            baseline_risk_prob=0.68,
            baseline_attendance=66.0,
            notes="[SYNTHETIC_DEMO_ONLY] Scheduled calculus + backprop remedial drill clinic.",
            created_at=now_iso,
        )
        target_store.rescore_intervention_outcome(
            outcome_id=oid1,
            followup_risk_prob=0.34,
            followup_attendance=79.5,
            rescored_at=now_iso,
        )
        interventions_seeded += 1

    if ("R24EA807", "SYNTHETIC_DEMO_ATTENDANCE_CHECKIN") not in existing_markers:
        target_store.record_intervention_baseline(
            srn="R24EA807",
            course_id=course_id,
            faculty_id="FAC-001",
            intervention_type="SYNTHETIC_DEMO_ATTENDANCE_CHECKIN",
            baseline_risk_prob=0.51,
            baseline_attendance=72.0,
            notes="[SYNTHETIC_DEMO_ONLY] Baseline check-in awaiting 2-week rescore.",
            created_at=now_iso,
        )
        interventions_seeded += 1

    return {
        "dataset_tag": "SYNTHETIC_DEMO_ONLY",
        "is_synthetic": True,
        "course_id": course_id,
        "bkt_concepts_seeded": bkt_seeded,
        "interventions_seeded": interventions_seeded,
        "total_intervention_outcomes": len(target_store.list_intervention_outcomes()),
    }


if __name__ == "__main__":
    summary = seed_demo()
    print(json.dumps(summary, indent=2))
