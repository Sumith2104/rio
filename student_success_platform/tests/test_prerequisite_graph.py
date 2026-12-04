"""
=============================================================================
UNIT TEST SUITE: PREREQUISITE KNOWLEDGE GRAPH (PACD-RAG PART 4)
AI-Powered Agentic Smart Campus Intelligence & Student Success Platform
Author: Sumith U (SRN: R24EA807), REVA University
=============================================================================
"""

import os
import sys
import json
import unittest

# Ensure src is in python path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.insert(0, os.path.join(project_root, "src"))

from prerequisite_graph import PrerequisiteKnowledgeGraph


class TestPrerequisiteKnowledgeGraph(unittest.TestCase):
    """Rigorous unit test suite for the curriculum prerequisite DAG."""

    @classmethod
    def setUpClass(cls):
        cls.json_path = os.path.join(project_root, "data", "concept_prerequisites.json")
        cls.pkg = PrerequisiteKnowledgeGraph(cls.json_path)

    def test_01_json_catalog_structure(self):
        """Test 1: Verify concept_prerequisites.json exists and adheres to schema."""
        self.assertTrue(os.path.exists(self.json_path), "JSON catalog file must exist.")
        with open(self.json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.assertIn("course_metadata", data)
        self.assertIn("concepts", data)
        self.assertIn("prerequisites", data)

        for concept in data["concepts"]:
            self.assertIn("id", concept)
            self.assertIn("name", concept)
            self.assertIn("unit", concept)
            self.assertIn("level", concept)

        for edge in data["prerequisites"]:
            self.assertIn("source", edge)
            self.assertIn("target", edge)

    def test_02_graph_construction_and_dag_validity(self):
        """Test 2: Verify NetworkX DiGraph creation and strictly valid DAG status."""
        val = self.pkg.validate_graph()
        self.assertTrue(val["is_valid_dag"], "The concept graph must be a valid DAG.")
        self.assertFalse(val["has_cycles"], "The concept graph must have zero cycles.")
        self.assertGreaterEqual(val["num_nodes"], 15, "Graph must contain at least 15 concepts.")
        self.assertGreaterEqual(val["num_edges"], 20, "Graph must contain at least 20 prerequisite edges.")
        self.assertEqual(len(val["unknown_endpoints"]), 0, "All edge endpoints must exist in concept catalog.")

    def test_03_zero_cycles_and_topological_sort(self):
        """Test 3: Verify cycle absence and complete topological ordering."""
        order = self.pkg.get_learning_sequence()
        self.assertEqual(len(order), self.pkg.graph.number_of_nodes())
        
        # Verify that for every edge u -> v, u appears before v in the topological sequence
        node_indices = {node: idx for idx, node in enumerate(order)}
        for u, v in self.pkg.graph.edges():
            self.assertLess(
                node_indices[u],
                node_indices[v],
                f"Prerequisite violation: '{u}' must precede '{v}' in the learning sequence."
            )

    def test_04_example_prerequisite_chain_from_specification(self):
        """Test 4: Verify canonical chain in v2.0 68-node DAG: Derivatives -> Chain Rule -> CompGraph -> Backprop -> NN Training."""
        self.assertIn("MATH_DERIV", self.pkg.get_direct_prerequisites("MATH_CHAIN_RULE"))
        self.assertIn("MATH_CHAIN_RULE", self.pkg.get_direct_prerequisites("DL_COMP_GRAPH"))
        self.assertIn("DL_COMP_GRAPH", self.pkg.get_direct_prerequisites("DL_BACKPROP"))
        self.assertIn("DL_BACKPROP", self.pkg.get_direct_prerequisites("DL_NN_TRAIN"))

        ancestors_nn_train = self.pkg.get_all_prerequisites("DL_NN_TRAIN")
        self.assertIn("MATH_DERIV", ancestors_nn_train)
        self.assertIn("MATH_CHAIN_RULE", ancestors_nn_train)
        self.assertIn("DL_BACKPROP", ancestors_nn_train)

    def test_05_transitive_ancestor_and_descendant_queries(self):
        """Test 5: Verify multi-hop ancestor and descendant closures."""
        deriv_descendants = self.pkg.get_all_dependents("MATH_DERIV")
        self.assertIn("MATH_CHAIN_RULE", deriv_descendants)
        self.assertIn("DL_BACKPROP", deriv_descendants)
        self.assertIn("DL_NN_TRAIN", deriv_descendants)

        log_reg_ancestors = self.pkg.get_all_prerequisites("ML_LOG_REG")
        self.assertIn("MATH_BAYES", log_reg_ancestors)
        self.assertIn("MATH_GRAD_DESC", log_reg_ancestors)

    def test_06_learner_evidence_mapping(self):
        """Test 6: Verify mapping assessment scores to concepts with non-punitive threshold."""
        scores = {
            "MATH_DERIV": 0.85,
            "MATH_CHAIN_RULE": 0.45,  # below 0.60
            "DL_BACKPROP": 90.0,       # 90% normalized to 0.90
            "DL_NN_TRAIN": 50.0        # 50% normalized to 0.50 -> below 0.60
        }
        diag = self.pkg.map_learner_evidence(scores, review_threshold=0.60)
        needs_review_ids = [c["id"] for c in diag["needs_review_concepts"]]
        proficient_ids = [c["id"] for c in diag["proficient_concepts"]]

        self.assertIn("MATH_CHAIN_RULE", needs_review_ids)
        self.assertIn("DL_NN_TRAIN", needs_review_ids)
        self.assertIn("MATH_DERIV", proficient_ids)
        self.assertIn("DL_BACKPROP", proficient_ids)

    def test_07_prerequisite_gap_tracing_and_filtering(self):
        """Test 7: Verify tracing prerequisite gaps isolates causal ancestors in valid order."""
        # Student wants to learn NN Training (DL_NN_TRAIN)
        # Weak in Chain Rule and Decision Trees
        weak_concepts = ["MATH_CHAIN_RULE", "ML_DEC_TREE"]
        result = self.pkg.trace_prerequisite_gaps("DL_NN_TRAIN", weak_concepts)

        # MATH_CHAIN_RULE is an ancestor of DL_NN_TRAIN
        # ML_DEC_TREE is NOT an ancestor of DL_NN_TRAIN
        self.assertEqual(result["diagnosed_prerequisite_gaps"], ["MATH_CHAIN_RULE"])
        self.assertIn("ML_DEC_TREE", result["unrelated_weak_concepts"])
        self.assertGreater(len(result["remediation_pathway"]), 0)
        self.assertEqual(result["remediation_pathway"][0]["concept_id"], "MATH_CHAIN_RULE")

    def test_08_error_handling_for_missing_concept(self):
        """Test 8: Verify graceful error handling when querying non-existent concepts."""
        with self.assertRaises(ValueError) as ctx:
            self.pkg.get_direct_prerequisites("NON_EXISTENT_CONCEPT_123")
        self.assertIn("NON_EXISTENT_CONCEPT_123", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

