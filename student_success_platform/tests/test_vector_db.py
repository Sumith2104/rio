"""
ChromaDB Vector Database Unit Tests (Hermetic PersistentClient + Optional Docker Gate)
======================================================================================
Removed obsolete MySQL port 3307 check (unused container removed in P1-13).
"""

import os
from pathlib import Path
import sys
import tempfile

import pytest
import requests

TESTS_DIR = Path(__file__).resolve().parent
SRC_DIR = TESTS_DIR.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from vector_db_manager import VectorDBManager


@pytest.fixture(scope="module")
def local_vdb():
    tmp_dir = tempfile.mkdtemp(prefix="pacd_chroma_test_")
    return VectorDBManager(host="127.0.0.1", port=59999, local_fallback_dir=tmp_dir)


@pytest.mark.skipif(
    os.getenv("RUN_DOCKER_TESTS") != "1",
    reason="Requires RUN_DOCKER_TESTS=1 for Docker Chroma HTTP container",
)
def test_01_docker_chroma_heartbeat():
    resp = requests.get("http://localhost:8001/api/v2/heartbeat", timeout=5)
    assert resp.status_code == 200
    assert "nanosecond heartbeat" in resp.text


def test_02_vector_collections_created(local_vdb):
    assert local_vdb.client is not None
    expected_cols = [
        local_vdb.COLLECTION_SYLLABUS,
        local_vdb.COLLECTION_NOTES,
        local_vdb.COLLECTION_QUESTION_BANK,
    ]
    for cname in expected_cols:
        coll = local_vdb.get_or_create_collection(cname)
        assert coll is not None


def test_03_document_upsert_and_count(local_vdb):
    test_docs = [
        "Multivariable Calculus Chain Rule computes partial derivatives across hidden neural layers.",
        "Reverse-mode automatic differentiation is the mathematical backbone of backpropagation.",
    ]
    test_metas = [
        {"unit": "Unit 1", "concept_id": "MATH_CHAIN_RULE", "type": "lecture_slide"},
        {"unit": "Unit 2", "concept_id": "DL_BACKPROP", "type": "lecture_slide"},
    ]
    test_ids = ["test_slide_chain_rule", "test_slide_backprop"]
    local_vdb.add_documents(
        collection_name=local_vdb.COLLECTION_NOTES,
        documents=test_docs,
        metadatas=test_metas,
        ids=test_ids,
    )
    count = local_vdb.get_or_create_collection(local_vdb.COLLECTION_NOTES).count()
    assert count >= 2


def test_04_semantic_search_accuracy(local_vdb):
    results = local_vdb.query_similar(
        collection_name=local_vdb.COLLECTION_NOTES,
        query_text="How do neural networks compute derivatives with chain rule?",
        n_results=2,
    )
    docs = results.get("documents", [])
    assert len(docs) > 0
    combined = " ".join(docs).lower()
    assert "chain rule" in combined or "differentiation" in combined


def test_05_metadata_filtering(local_vdb):
    results = local_vdb.query_similar(
        collection_name=local_vdb.COLLECTION_NOTES,
        query_text="Chain rule derivatives",
        n_results=1,
        where_filter={"concept_id": "MATH_CHAIN_RULE"},
    )
    metas = results.get("metadatas", [])
    assert len(metas) > 0
    assert metas[0]["concept_id"] == "MATH_CHAIN_RULE"
