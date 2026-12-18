"""Run against the live service: python3 -m pytest -q tests/test_deployed.py --base-url https://..."""
import httpx

EXEC = {"id": "ST-003", "role": "claims_executive"}


def test_probes(base_url):
    assert httpx.get(f"{base_url}/healthz", timeout=20).json()["status"] == "ok"
    r = httpx.get(f"{base_url}/readyz", timeout=20)
    body = r.json()
    assert r.status_code == 200 and body["model_mode"] in ("local", "llm")
    if body["model_mode"] == "llm":     # LLM mode must actually be wired (key present) and on the free/approved chain
        assert body["llm"]["enabled"] and body["llm"]["chain"]


def test_local_answer_and_refusal(base_url):
    r = httpx.post(f"{base_url}/ask", json={"question": "What is the payable amount on claim CL-26-0002846?", "user": EXEC}, timeout=30)
    body = r.json()
    assert r.status_code == 200 and isinstance(body["value"], int) and body["sources"]
    r = httpx.post(f"{base_url}/ask", json={"question": "Status of CL-26-0002846?", "user": {"id": "CU-10001", "role": "customer"}}, timeout=30)
    assert r.json()["refused"] is True


def test_rejects_bad_envelope(base_url):
    assert httpx.post(f"{base_url}/ask", json={"question": "hi"}, timeout=20).status_code == 422


def test_follow_up_survives(base_url):
    conv = "deployed-follow-up"
    httpx.post(f"{base_url}/ask", json={"question": "Status of claim CL-26-0002846?", "user": EXEC, "conversation_id": conv}, timeout=30)
    r = httpx.post(f"{base_url}/ask", json={"question": "And how much is payable on it?", "user": EXEC, "conversation_id": conv}, timeout=30)
    assert isinstance(r.json()["value"], int)
