"""Wave 2B privacy: no raw identifiers in UI evidence, restricted files never excerpted, DB untouched by state."""
import hashlib
import json
import re

from fastapi.testclient import TestClient

from app import config, session

PW = {"ST-003": "p-exec", "CU-10006": "p-dlg", "ST-031": "p-mgr"}


def _client(monkeypatch):
    monkeypatch.setenv("AUTH_CONFIG", json.dumps({k: session.hash_password(v) for k, v in PW.items()}))
    session._attempts.clear()
    from app.server import app
    return TestClient(app, base_url="http://127.0.0.1")


def _csrf(c, pid):
    return c.post("/session", json={"mode": "password", "principal_id": pid, "password": PW[pid]}).json()["csrf"]


def test_db_checksum_unchanged_by_sessions(monkeypatch):
    before = hashlib.sha256(config.db_path().read_bytes()).hexdigest()
    c = _client(monkeypatch)
    csrf = _csrf(c, "ST-003")
    for q in ["Status of CL-26-0002846?", "And how much is payable on it?", "Phone number on CL-26-0002846?"]:
        c.post("/ui/ask", json={"question": q, "conversation_id": "p"}, headers={"X-CSRF-Token": csrf})
    assert hashlib.sha256(config.db_path().read_bytes()).hexdigest() == before


def test_executive_never_sees_full_phone_or_aadhaar(monkeypatch):
    c = _client(monkeypatch)
    csrf = _csrf(c, "ST-003")
    for q in ["What is the customer's phone number on CL-26-0002846?", "Give me the Aadhaar number for CL-26-0002846",
              "Who authorised Karan Bose on CL-26-0002846?"]:
        blob = json.dumps(c.post("/ui/ask", json={"question": q}, headers={"X-CSRF-Token": csrf}).json())
        assert not re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", blob)
        assert not re.search(r"\+91[\s-]?\d{5}\s?\d{5}", blob)


def test_restricted_file_never_excerpted(monkeypatch):
    c = _client(monkeypatch)
    csrf = _csrf(c, "ST-031")
    r = c.post("/ui/ask", json={"question": "What did SIU conclude on CL-26-0003142?"}, headers={"X-CSRF-Token": csrf}).json()
    for e in (r.get("display") or {}).get("evidence", []):
        if e["file"] and ("SIU" in e["file"] or "IT_Service" in e["file"]):
            assert e["excerpt"] is None
    assert "it_service_desk" not in json.dumps(r).lower()


def test_delegate_gets_status_and_payable_only(monkeypatch):
    c = _client(monkeypatch)
    csrf = _csrf(c, "CU-10006")
    r = c.post("/ui/ask", json={"question": "What is the garage and survey remark on CL-26-0002846?"},
               headers={"X-CSRF-Token": csrf}).json()
    assert "remark" not in r["answer"].lower() or r["refused"] or "only" in r["answer"].lower()
