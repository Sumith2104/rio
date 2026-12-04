"""
BKT Concept Mastery & Prerequisite-Aware Adaptive Quiz Engine (Features F1 & F2)
================================================================================
- Standard 4-parameter Bayesian Knowledge Tracing (BKT):
    `P(L_0) = 0.35`, `P(T) = 0.20`, `P(S) = 0.10`, `P(G) = 0.25`.
- Persists per-student, per-concept mastery in `LocalStateStore` (`bkt_mastery` table).
- Selects next adaptive drill from the earliest/weakest unmastered prerequisite
  ancestor (`p_mastery < TAU_MASTERY`) in topological DAG order.
- Generates layered DAG nodes & edges + `path_to_target` for the interactive
  Concept Mastery Heatmap (`F1`).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from local_state_store import LocalStateStore, state_store
from platform_config import TAU_MASTERY
from prerequisite_graph import PrerequisiteKnowledgeGraph


class BKTMasteryService:
    """Bayesian Knowledge Tracing + Prerequisite DAG Mastery Projector."""

    def __init__(
        self,
        pkg: PrerequisiteKnowledgeGraph,
        store: Optional[LocalStateStore] = None,
        p_init: float = 0.35,
        p_transit: float = 0.20,
        p_slip: float = 0.10,
        p_guess: float = 0.25,
    ):
        self.pkg = pkg
        self.state = store or state_store
        self.p_init = p_init
        self.p_transit = p_transit
        self.p_slip = p_slip
        self.p_guess = p_guess

    def _compute_bkt_posterior(self, prior: float, is_correct: bool) -> float:
        """Apply single Bayes observation update + skill acquisition transition."""
        p_l = max(0.01, min(0.99, float(prior)))
        if is_correct:
            num = p_l * (1.0 - self.p_slip)
            den = num + (1.0 - p_l) * self.p_guess
        else:
            num = p_l * self.p_slip
            den = num + (1.0 - p_l) * (1.0 - self.p_guess)
        posterior_given_obs = num / max(1e-9, den)
        next_mastery = posterior_given_obs + (1.0 - posterior_given_obs) * self.p_transit
        return round(min(0.99, max(0.02, next_mastery)), 4)

    def get_effective_mastery_map(
        self,
        srn: str,
        course_id: str,
        ia_weak_scores: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Merge persisted BKT mastery state with IA formative evidence."""
        persisted = self.state.get_bkt_mastery_map(srn, course_id)
        ia_map: Dict[str, float] = {}
        for rec in ia_weak_scores or []:
            cid = rec.get("topic_id")
            if cid:
                pct = float(rec.get("score_percentage") or 50.0) / 100.0
                ia_map[cid] = round(min(0.95, max(0.10, pct)), 4)

        out: Dict[str, Dict[str, Any]] = {}
        for cid in self.pkg.concept_catalog:
            if cid in persisted:
                p_m = persisted[cid]["p_mastery"]
                source = "bkt_persisted"
                attempts = persisted[cid]["attempts"]
            elif cid in ia_map:
                p_m = ia_map[cid]
                source = "ia_assessment_seed"
                attempts = 1
            else:
                p_m = self.p_init
                source = "bkt_prior"
                attempts = 0
            status = (
                "MASTERED"
                if p_m >= TAU_MASTERY
                else ("DEFICIT" if p_m < 0.45 else "LEARNING")
            )
            out[cid] = {
                "p_mastery": p_m,
                "status": status,
                "attempts": attempts,
                "source": source,
            }
        return out

    def update_concept_mastery(
        self,
        srn: str,
        course_id: str,
        concept_id: str,
        is_correct: bool,
        ia_weak_scores: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Update BKT posterior for `concept_id` and persist cleanly in SQLite."""
        eff = self.get_effective_mastery_map(srn, course_id, ia_weak_scores=ia_weak_scores)
        prior = eff.get(concept_id, {}).get("p_mastery", self.p_init)
        new_p = self._compute_bkt_posterior(prior, is_correct)
        saved = self.state.upsert_bkt_mastery(
            srn=srn,
            course_id=course_id,
            concept_id=concept_id,
            p_mastery=new_p,
            is_correct=is_correct,
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        saved["prior_mastery"] = prior
        saved["tau_mastery"] = TAU_MASTERY
        saved["mastered_now"] = new_p >= TAU_MASTERY
        return saved

    def select_weakest_prerequisite(
        self,
        srn: str,
        course_id: str,
        goal_concept: str = "DL_BACKPROP",
        ia_weak_scores: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Traverse `goal_concept` + all its transitive prerequisites in topological order
        and select the earliest upstream ancestor below `TAU_MASTERY` (or lowest p_mastery).
        """
        eff = self.get_effective_mastery_map(srn, course_id, ia_weak_scores=ia_weak_scores)
        if goal_concept not in self.pkg.graph:
            goal_concept = "DL_BACKPROP" if "DL_BACKPROP" in self.pkg.graph else next(iter(self.pkg.concept_catalog))

        ancestors = set(self.pkg.get_all_prerequisites(goal_concept))
        ancestors.add(goal_concept)
        topo_chain = self.pkg.get_learning_sequence(list(ancestors))

        unmastered_upstream = [
            cid for cid in topo_chain if eff.get(cid, {}).get("p_mastery", self.p_init) < TAU_MASTERY
        ]
        if unmastered_upstream:
            chosen = min(
                unmastered_upstream[:3],  # earliest bottlenecks in topological order
                key=lambda cid: eff.get(cid, {}).get("p_mastery", self.p_init),
            )
            reason = "weakest_upstream_ancestor"
        else:
            chosen = min(
                topo_chain,
                key=lambda cid: eff.get(cid, {}).get("p_mastery", self.p_init),
            )
            reason = "all_prerequisites_mastered_reinforcement"

        return {
            "recommended_concept_id": chosen,
            "goal_concept_id": goal_concept,
            "selection_reason": reason,
            "bkt_mastery_before": eff.get(chosen, {}).get("p_mastery", self.p_init),
            "tau_mastery": TAU_MASTERY,
            "ancestor_chain": topo_chain,
        }

    def build_student_mastery_dag_payload(
        self,
        srn: str,
        course_id: str,
        target_concept: str = "DL_BACKPROP",
        ia_scores: Optional[List[Dict[str, Any]]] = None,
        full_graph: bool = False,
    ) -> Dict[str, Any]:
        """Build layered DAG heatmap JSON + shortest prerequisite remediation path (F1)."""
        eff = self.get_effective_mastery_map(srn, course_id, ia_weak_scores=ia_scores)
        if target_concept not in self.pkg.graph:
            target_concept = next(iter(self.pkg.concept_catalog))

        ancestors = self.pkg.get_all_prerequisites(target_concept)
        focus_set = set(self.pkg.concept_catalog.keys()) if full_graph else (set(ancestors) | {target_concept})
        # Include any explicit IA scored nodes even if slightly downstream
        for rec in ia_scores or []:
            if rec.get("topic_id") in self.pkg.concept_catalog:
                focus_set.add(rec["topic_id"])

        topo_nodes = self.pkg.get_learning_sequence(list(focus_set))
        depths: Dict[str, int] = {}
        for cid in topo_nodes:
            preds = [p for p in self.pkg.graph.predecessors(cid) if p in focus_set]
            depths[cid] = (max(depths[p] for p in preds) + 1) if preds else 0

        nodes_out = []
        mastered_cnt, deficit_cnt = 0, 0
        for cid in topo_nodes:
            meta = self.pkg.concept_catalog[cid]
            m = eff[cid]
            if m["status"] == "MASTERED":
                mastered_cnt += 1
            elif m["status"] == "DEFICIT":
                deficit_cnt += 1
            nodes_out.append({
                "id": cid,
                "name": meta.get("name", cid),
                "unit": meta.get("unit", "General"),
                "bloom": meta.get("bloom_taxonomy", "Understand"),
                "layer": depths.get(cid, 0),
                "p_mastery": m["p_mastery"],
                "mastery_pct": round(m["p_mastery"] * 100.0, 1),
                "status": m["status"],
                "attempts": m["attempts"],
                "is_target": cid == target_concept,
                "is_on_target_path": cid in ancestors or cid == target_concept,
            })

        edges_out = [
            {
                "source": u,
                "target": v,
                "on_target_path": (u in ancestors or u == target_concept)
                and (v in ancestors or v == target_concept),
            }
            for u, v in self.pkg.graph.edges()
            if u in focus_set and v in focus_set
        ]

        rec_next = self.select_weakest_prerequisite(srn, course_id, target_concept, ia_scores)
        return {
            "status": "success",
            "srn": srn,
            "course_id": course_id,
            "target_concept_id": target_concept,
            "tau_mastery": TAU_MASTERY,
            "total_dag_concepts": len(self.pkg.concept_catalog),
            "subgraph_nodes_count": len(nodes_out),
            "mastered_count": mastered_cnt,
            "deficit_count": deficit_cnt,
            "next_recommended_concept": rec_next["recommended_concept_id"],
            "nodes": nodes_out,
            "edges": edges_out,
        }
