"""Follow-up memory: scoped to caller, role, conversation and session; whitelisted slots only; expires."""
import time

from app import dialogue


def test_scoped_by_principal_role_and_conversation():
    dialogue.put("CU-1", "customer", "c1", {"claim_no": "CL-26-0000001"})
    assert dialogue.get("CU-1", "customer", "c1") == {"claim_no": "CL-26-0000001"}
    assert dialogue.get("CU-2", "customer", "c1") == {}
    assert dialogue.get("CU-1", "claims_manager", "c1") == {}
    assert dialogue.get("CU-1", "customer", "c2") == {}
    assert dialogue.get("CU-1", "customer", "c1", session="other") == {}


def test_no_conversation_no_memory():
    dialogue.put("CU-1", "customer", None, {"claim_no": "CL-26-0000001"})
    assert dialogue.get("CU-1", "customer", None) == {}


def test_only_whitelisted_slots_are_kept():
    dialogue.put("CU-3", "customer", "c1", {"claim_no": "CL-26-0000002", "answer": "secret", "aadhaar": "1234"})
    assert dialogue.get("CU-3", "customer", "c1") == {"claim_no": "CL-26-0000002"}


def test_expiry(monkeypatch):
    dialogue.put("CU-4", "customer", "c1", {"claim_no": "CL-26-0000003"})
    real = time.time
    monkeypatch.setattr(dialogue.time, "time", lambda: real() + dialogue.TTL_S + 5)
    assert dialogue.get("CU-4", "customer", "c1") == {}
