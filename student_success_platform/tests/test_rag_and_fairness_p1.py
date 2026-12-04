"""
Tests for P1-19 (4-Ablation >=50-Query RAG Eval + NLI Check) & P1-20 (Fairness Mitigation).
"""

from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fairness_audit_service import FairnessAuditService
from rag_benchmark_evaluator import RAGBenchmarkEvaluator
from rag_guard_service import RAGFaithfulnessGuard


def test_p1_19_rag_benchmark_50_plus_queries_and_4_ablations():
    ev = RAGBenchmarkEvaluator()
    res = ev.run_benchmark_suite(top_k=5)

    assert res["corpus_documents"] == 68
    assert res["evaluated_queries_count"] >= 50
    assert len(res["queries_by_module"]) >= 3
    assert "MiniLM" in res["embedding_model"]

    ablations = {a["ablation"]: a for a in res["ablations_comparison"]}
    assert set(ablations.keys()) == {
        "dense_only",
        "bm25_only",
        "hybrid_rrf",
        "hybrid_rrf_okf_scaffold",
    }
    for name, metrics in ablations.items():
        assert 0.0 <= metrics["recall_at_5"] <= 1.0, name
        assert 0.0 <= metrics["mrr"] <= 1.0, name
        assert 0.0 <= metrics["mean_lexical_faithfulness"] <= 1.0, name
        assert metrics["nli_sample_size"] == 15
        assert 0.0 <= metrics["lexical_vs_nli_agreement_rate"] <= 1.0

    # OKF scaffolding should materially improve prerequisite ancestor recall over dense_only
    assert (
        ablations["hybrid_rrf_okf_scaffold"]["prerequisite_ancestor_recall"]
        >= ablations["dense_only"]["prerequisite_ancestor_recall"]
    )


def test_p1_19_rag_guard_nli_agreement():
    guard = RAGFaithfulnessGuard()
    contexts = [
        "Multivariable chain rule computes layer-by-layer error gradients during backpropagation.",
        "Reverse-mode automatic differentiation accumulates upstream partial derivatives.",
    ]
    grounded = "Backpropagation relies on the multivariable chain rule and reverse-mode automatic differentiation to pass gradients upstream."
    out = guard.evaluate_grounding_nli_sample("Explain backprop", contexts, grounded)
    assert out["lexical_score"] > 0.4
    assert out["nli_entailment_score"] > 0.3
    assert isinstance(out["binary_agreement"], bool)


def test_p1_20_fairness_audit_and_threshold_mitigation():
    svc = FairnessAuditService()
    res = svc.run_full_system_fairness_audit()

    assert res["dataset_origin"] == "SYNTHETIC_DEMO_ONLY"
    assert res["is_synthetic"] is True
    assert res["test_cohort_size"] == 300

    for attr in ("gender", "quota", "domicile"):
        audit = res["baseline_audits_by_attribute"][attr]
        assert "max_tpr_gap" in audit
        assert "max_fpr_gap" in audit
        assert len(audit["subgroups"]) >= 2

    mit = res["mitigation"]
    assert len(mit["per_group_thresholds"]) >= 3
    assert "utility_tradeoff" in mit
    assert "accuracy_delta" in mit["utility_tradeoff"]
