"""
Flux AI Gateway Service Tests (Hermetic PII Masking + Fallback + Optional Live Gate)
====================================================================================
"""

import os
from pathlib import Path
import sys

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from flux_ai_service import FluxAIService


def test_offline_pii_masking_and_fallback(monkeypatch):
    ai = FluxAIService()
    captured_payloads = []

    class DummyResp:
        status_code = 200

        @staticmethod
        def json():
            return {"choices": [{"message": {"content": "Explained safely."}}]}

    def fake_post(url, json=None, headers=None, timeout=25):
        captured_payloads.append(json)
        return DummyResp()

    import flux_ai_service as mod

    monkeypatch.setattr(mod.requests, "post", fake_post)
    res = ai.chat_completion(
        [{"role": "user", "content": "Help Sumith U (R24EA807, sumith@reva.edu.in, +919876543210) with Chain Rule."}],
        student_name="Sumith U",
        srn="R24EA807",
        email="sumith@reva.edu.in",
    )
    assert res["content"] == "Explained safely."
    egress = captured_payloads[0]["messages"][0]["content"]
    assert "Sumith U" not in egress
    assert "R24EA807" not in egress
    assert "sumith@reva.edu.in" not in egress
    assert "9876543210" not in egress


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_CLOUD_TESTS") != "1",
    reason="Live Flux AI check runs only when RUN_LIVE_CLOUD_TESTS=1",
)
def test_live_gateway_chat_completion():
    ai = FluxAIService()
    res = ai.chat_completion([{"role": "user", "content": "Respond with VERIFIED"}], max_tokens=10)
    assert res.get("success") is True
