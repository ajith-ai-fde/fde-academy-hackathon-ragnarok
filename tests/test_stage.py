"""The staged deployment directory holds what the service needs and nothing it must not ship."""
import json
from pathlib import Path

from scripts.stage import stage


def test_stage_contents(tmp_path):
    out = tmp_path / "service"
    m = stage(out)
    paths = {f["path"] for f in m["files"]}
    for need in ("Dockerfile", "app/app.py", "app/server.py", "app/requirements.txt", "app/ingest/reviewed.json",
                 ".index/index.json", "data/database/lanesure_claims.db"):
        assert need in paths, need
    assert any(p.startswith("data/documents/") for p in paths)
    assets = Path(__file__).resolve().parents[1] / "app/static/assets"
    for asset in assets.glob("*.webp"):
        assert f"app/static/assets/{asset.name}" in paths
    for p in paths:
        assert not p.endswith(".env") and "__pycache__" not in p
        assert not p.startswith(("tests/", "docs/", "eval/", "tools/", "scenarios/", "web/", ".state/", "screenshots/", "hackathon/"))
    idx = json.loads((out / ".index" / "index.json").read_text())
    assert "/Users/" not in idx["data_dir"]
    assert m["fingerprint"] == idx["fingerprint"]
