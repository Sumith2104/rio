"""
Fluxbase Database Tests (Hermetic Parameterized SQL + Optional Live Cloud Gate)
==============================================================================
Verifies parameterized `execute_safe` SQL generation/injection escaping offline on every
CI run; live cloud queries execute when `RUN_LIVE_CLOUD_TESTS=1`.
"""

import os
from pathlib import Path
import sys

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fluxbase_client import FluxbaseClient


def test_offline_execute_safe_escapes_sqli(monkeypatch):
    """Verify FluxbaseClient.execute_safe renders escaped literals and rejects stacked identifiers."""
    client = FluxbaseClient()
    captured = []

    def fake_exec(sql_query: str):
        captured.append(sql_query)
        return {"success": True, "rows": []}

    monkeypatch.setattr(client, "execute_query", fake_exec)
    client.get_student_by_srn("R24EA807' OR '1'='1; DROP TABLE students;--")
    assert len(captured) == 1
    assert "DROP TABLE" in captured[0]
    assert "''" in captured[0]  # escaped inside string literal, zero breakout

    with pytest.raises(KeyError):
        client.execute_safe("SELECT * FROM students WHERE srn = :srn;", {})


def test_offline_execute_query_isolates_read_cache(monkeypatch):
    """Verify read queries include Cache-Control headers and unique req nonce on wire payload."""
    client = FluxbaseClient()
    sent_payloads = []

    class FakeResp:
        status_code = 200
        text = "{}"

        @staticmethod
        def json():
            return {"success": True, "result": {"rows": []}}

    def fake_post(url, json=None, headers=None, timeout=15):
        sent_payloads.append((json, headers))
        return FakeResp()

    monkeypatch.setattr("fluxbase_client.requests.post", fake_post)
    client.execute_safe("SELECT user_id FROM platform_users WHERE user_id = :id;", {"id": "USR_807"})
    client.execute_safe("SELECT user_id FROM platform_users WHERE user_id = :id;", {"id": "USR_FAC01"})

    assert len(sent_payloads) == 2
    q1, h1 = sent_payloads[0]
    q2, h2 = sent_payloads[1]
    assert h1.get("Cache-Control", "").startswith("no-store")
    assert q1["query"].startswith("/* req_") and q2["query"].startswith("/* req_")
    assert q1["query"][:22] != q2["query"][:22]


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_CLOUD_TESTS") != "1",
    reason="Live Fluxbase Cloud check runs only when RUN_LIVE_CLOUD_TESTS=1",
)
def test_live_fluxbase_connection_and_queries():
    client = FluxbaseClient()
    res = client.execute_query("SELECT 1 as live_check;")
    assert res.get("success") is True
    assert res["rows"][0]["live_check"] == 1
    student = client.get_student_by_srn("R24EA807")
    assert student is not None
