"""Stage the reviewed deployment directory for Railway (or any container host).

Copies only what the service needs: the supplied Dockerfile, app code, built UI (if present), the verified
evidence index and the original synthetic data. Never secrets, local state, tests, docs, tools or caches.
Writes STAGE_MANIFEST.json (path, bytes, sha256) so the image can be compared with what was reviewed.

    python3 scripts/stage.py --out .build/service [--require-ui]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

NEVER = {".env", ".DS_Store"}
NEVER_DIRS = {"__pycache__", ".pytest_cache", "node_modules"}
RAILWAY = {   # config as code: Dockerfile build, one replica, readiness on /readyz
    "$schema": "https://railway.com/railway.schema.json",
    "build": {"builder": "DOCKERFILE", "dockerfilePath": "Dockerfile"},
    "deploy": {"numReplicas": 1, "healthcheckPath": "/readyz", "healthcheckTimeout": 300,
               "restartPolicyType": "ON_FAILURE", "restartPolicyMaxRetries": 5},
}
DOCKERIGNORE = "**/.env\n**/__pycache__\n**/*.pyc\n.state\n"


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _copy_tree(src: Path, dst: Path, suffixes: set[str] | None = None) -> None:
    for p in sorted(src.rglob("*")):
        if not p.is_file() or p.name in NEVER or set(p.relative_to(src).parts) & NEVER_DIRS:
            continue
        if suffixes is not None and p.suffix not in suffixes:
            continue
        out = dst / p.relative_to(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)


def stage(out: Path, require_ui: bool = False) -> dict:
    from app import config
    from app.retrieval import _still_valid

    index = config.index_dir() / "index.json"
    if not index.exists():
        raise SystemExit("No evidence index: run `python3 -m app.ingest --verify` first.")
    data = json.loads(index.read_text(encoding="utf-8"))
    if not _still_valid(data):
        raise SystemExit("The evidence index is stale for the current data: rebuild it with `python3 -m app.ingest --verify`.")
    static = ROOT / "app" / "static" / "index.html"
    if require_ui and not static.exists():
        raise SystemExit("Release staging needs the built UI: run `npm --prefix web run build` first.")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(ROOT / "Dockerfile", out / "Dockerfile")
    (out / ".dockerignore").write_text(DOCKERIGNORE, encoding="utf-8")
    (out / "railway.json").write_text(json.dumps(RAILWAY, indent=2), encoding="utf-8")
    _copy_tree(ROOT / "app", out / "app", {".py", ".json", ".txt", ".html", ".js", ".css", ".svg", ".png", ".webp", ".ico", ".woff2", ".webmanifest"})
    _copy_tree(config.data_dir(), out / "data")
    (out / ".index").mkdir()
    shutil.copy2(index, out / ".index" / "index.json")

    files = sorted(p for p in out.rglob("*") if p.is_file())
    manifest = {"fingerprint": data["fingerprint"], "ui": static.exists(),
                "files": [{"path": p.relative_to(out).as_posix(), "bytes": p.stat().st_size, "sha256": _sha(p)} for p in files]}
    (out / "STAGE_MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=".build/service")
    ap.add_argument("--require-ui", action="store_true")
    a = ap.parse_args()
    m = stage((ROOT / a.out).resolve() if not Path(a.out).is_absolute() else Path(a.out), a.require_ui)
    total = sum(f["bytes"] for f in m["files"])
    print(f"Staged {len(m['files'])} files, {total / 1e6:.1f} MB, index {m['fingerprint'][:12]}, UI {'yes' if m['ui'] else 'no'} -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
