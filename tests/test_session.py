"""Wave 2B: sessions. Identity comes only from the server session; CSRF, origin and expiry are enforced."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app import session, state_store

PASSWORDS = {"CU-11503": "test-cu-pass", "ST-003": "test-exec-pass", "ST-031": "test-mgr-pass", "CU-10006": "test-dlg-pass"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("AUTH_CONFIG", json.dumps({k: session.hash_password(v) for k, v in PASSWORDS.items()}))
    session._attempts.clear()
    from app.server import app
    return TestClient(app, base_url="http://127.0.0.1")


def sign_in(client, pid=None, pw=None):
    body = {"mode": "guest"} if pid is None else {"mode": "password", "principal_id": pid, "password": pw}
    return client.post("/session", json=body)


def ask(client, csrf, q, conv="c1"):
    return client.post("/ui/ask", json={"question": q, "conversation_id": conv}, headers={"X-CSRF-Token": csrf})


def test_signed_out_by_default(client):
    assert client.get("/session").json()["signed_in"] is False
    assert client.post("/ui/ask", json={"question": "hi"}).status_code == 401


def test_password_sign_in_sets_hardened_cookie(client):
    r = sign_in(client, "ST-003", PASSWORDS["ST-003"])
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "claims_executive" and body["csrf"] and body["principal_id"] == "ST-003"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert r.headers["cache-control"] == "no-store"


def test_wrong_password_and_unknown_id_look_the_same(client):
    a = sign_in(client, "ST-003", "nope")
    b = sign_in(client, "ST-999", "nope")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_rate_limited(client):
    codes = [sign_in(client, "ST-031", "wrong").status_code for _ in range(7)]
    assert codes[-1] == 429


def test_role_cannot_be_chosen_by_browser(client):
    assert client.post("/session", json={"mode": "password", "principal_id": "ST-003", "password": PASSWORDS["ST-003"],
                                         "role": "claims_manager"}).status_code == 422
    csrf = sign_in(client, "ST-003", PASSWORDS["ST-003"]).json()["csrf"]
    r = client.post("/ui/ask", json={"question": "hi", "user": {"id": "ST-031", "role": "claims_manager"}},
                    headers={"X-CSRF-Token": csrf})
    assert r.status_code == 422


def test_csrf_and_origin_required(client):
    csrf = sign_in(client, "ST-003", PASSWORDS["ST-003"]).json()["csrf"]
    assert client.post("/ui/ask", json={"question": "hi"}).status_code == 403
    assert client.post("/ui/ask", json={"question": "hi"}, headers={"X-CSRF-Token": "forged"}).status_code == 403
    r = client.post("/ui/ask", json={"question": "hi"}, headers={"X-CSRF-Token": csrf, "Origin": "https://evil.example"})
    assert r.status_code == 403
    assert sign_in(client).status_code == 200
    assert client.post("/session", json={"mode": "guest"}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_answer_uses_server_principal_and_evidence_is_safe(client):
    csrf = sign_in(client, "ST-003", PASSWORDS["ST-003"]).json()["csrf"]
    r = ask(client, csrf, "What is the payable amount on claim CL-26-0002846?").json()
    assert isinstance(r["value"], int)
    ev = r["display"]["evidence"]
    assert ev and all(set(e) >= {"source", "excerpt", "note"} for e in ev)
    assert r["display"]["breakdown"]["payable"] == r["value"]


def test_guest_has_no_record_access_but_can_ask_policy(client):
    csrf = sign_in(client).json()["csrf"]
    assert ask(client, csrf, "What is the status of claim CL-26-0002846?").json()["refused"] is True
    r = ask(client, csrf, "Does Nil Dep remove tyre depreciation? Answer yes or no.").json()
    assert r["value"] == "no" and not r["refused"]


def test_public_chat_suggestions_cite_claims_procedure(client):
    assert sign_in(client).json()["password_sign_in"] is True
    profile = client.get("/session").json()
    assert profile["guest"] and profile["password_sign_in"]
    for clause, question, expected in [
        ("F1", "How do I report an accident?", "helpline"),
        ("F6", "Which documents do I need for a claim?", "driving licence"),
        ("F4", "Which garages offer cashless repairs?", "network garage"),
        ("F5", "How long does settlement take?", "7 days"),
    ]:
        result = ask(client, profile["csrf"], question, conv=clause).json()
        assert not result["refused"] and expected in result["answer"]
        assert result["display"]["evidence"][0]["locator"] == f"clause {clause}"


def test_customer_sees_own_open_claims_as_choices(client):
    csrf = sign_in(client, "CU-11503", PASSWORDS["CU-11503"]).json()["csrf"]
    r = ask(client, csrf, "What is the status of my claim?").json()
    assert len(r["display"]["choices"]) == 3


def test_sign_out_revokes(client):
    csrf = sign_in(client, "ST-003", PASSWORDS["ST-003"]).json()["csrf"]
    sid = client.cookies.get(session.COOKIE)
    client.delete("/session")
    client.cookies.set(session.COOKIE, sid)
    assert ask(client, csrf, "hi").status_code == 401


def test_idle_expiry(client, monkeypatch):
    csrf = sign_in(client, "ST-003", PASSWORDS["ST-003"]).json()["csrf"]
    real = time.time
    monkeypatch.setattr(session.time, "time", lambda: real() + session.IDLE_S + 5)
    assert ask(client, csrf, "hi").status_code == 401


def test_reload_rotates_csrf(client):
    first = sign_in(client, "ST-003", PASSWORDS["ST-003"]).json()["csrf"]
    second = client.get("/session").json()["csrf"]
    assert first != second
    assert ask(client, first, "hi").status_code == 403
    assert ask(client, second, "What is the reporting deadline under wording v4?").status_code == 200


def test_fails_closed_without_state(client, monkeypatch):
    monkeypatch.setattr(state_store, "connect", lambda: None)
    assert sign_in(client).status_code == 503


def test_state_store_refuses_to_live_inside_claims_data(monkeypatch):
    from app import config
    monkeypatch.setenv("STATE_DB_PATH", str(config.data_dir() / "database" / "state.sqlite3"))
    state_store.reset_for_tests()
    try:
        assert state_store.connect() is None
    finally:
        monkeypatch.undo()
        state_store.reset_for_tests()
