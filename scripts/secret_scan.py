"""Secret scan to run before every push. Stdlib only; exits 1 on any finding and never prints a secret's value.

Scans every file git would publish (tracked plus untracked-but-not-ignored), the staging area, the full git history
and the staged deployment directory. It looks for provider key shapes, private keys, password assignments, and the
exact values of every variable in app/.env (read locally, compared, never echoed). The supplied synthetic data room
under data/ is kit material and is skipped.

    python scripts/secret_scan.py [--history] [--extra .build/service]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "openrouter_key": re.compile(r"sk-or-v1-[0-9a-f]{20,}"),
    "openai_style_key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}"),
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |)PRIVATE KEY-----"),
    "railway_token": re.compile(r"RAILWAY_(?:API_)?TOKEN[ \t]*=[ \t]*[^\s<$]{10,}"),
    # A value assigned on the same line. Placeholders (<...>, ${...}, $VAR) and secret-manager refs are not values.
    "key_assignment": re.compile(r"(?:OPENROUTER_API_KEY|AUTH_CONFIG|API_KEY|SECRET_KEY)[ \t]*[=:][ \t]*['\"]?(?![<$])[A-Za-z0-9{\"][^\s'\"]{12,}"),
}
SECRET_REF = re.compile(r"[a-z][a-z0-9-]{2,40}:(?:\d+|latest)")
SKIP_PREFIXES = ("data/", "web/node_modules/", "app/static/assets/")
SKIP_FILES = {"scripts/secret_scan.py"}


def env_values() -> dict[str, str]:
    out = {}
    env = ROOT / "app" / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            k, eq, v = line.strip().partition("=")
            if eq and k and not k.startswith("#") and len(v.strip()) >= 12:
                out[k.strip()] = v.strip()
    return out


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout


def scan_text(label: str, text: str, secrets: dict[str, str], findings: list[str]) -> None:
    for name, rx in PATTERNS.items():
        for m in rx.finditer(text):
            value = re.split(r"[=:]", m.group(0), maxsplit=1)[-1].strip(" \t'\"").split(",")[0]
            if name == "key_assignment" and SECRET_REF.fullmatch(value):
                continue   # a secret-manager reference such as lanesure-auth:1, not a value
            findings.append(f"{label}: {name}")
            break
    for k, v in secrets.items():
        if v in text:
            findings.append(f"{label}: value of app/.env {k}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", action="store_true", help="also scan every commit in git history")
    ap.add_argument("--extra", action="append", default=[], help="extra directory to scan, e.g. .build/service")
    a = ap.parse_args()
    secrets = env_values()
    findings: list[str] = []
    files = set(git("ls-files").splitlines()) | set(git("ls-files", "--others", "--exclude-standard").splitlines())
    n = 0
    for f in sorted(files):
        if f.startswith(SKIP_PREFIXES) or f in SKIP_FILES:
            continue
        p = ROOT / f
        if not p.is_file() or p.stat().st_size > 5_000_000:
            continue
        n += 1
        scan_text(f, p.read_text(encoding="utf-8", errors="ignore"), secrets, findings)
    scan_text("staged diff", git("diff", "--cached"), secrets, findings)
    for d in a.extra:
        base = (ROOT / d).resolve()
        for p in base.rglob("*"):
            rel = p.relative_to(base).as_posix()
            if p.is_file() and not rel.startswith("data/") and p.stat().st_size < 5_000_000:
                n += 1
                if p.name == ".env":
                    findings.append(f"{d}/{rel}: .env file in deploy directory")
                scan_text(f"{d}/{rel}", p.read_text(encoding="utf-8", errors="ignore"), secrets, findings)
    if a.history:
        hist = git("log", "-p", "--all", "--", ".", ":(exclude)data", ":(exclude)scripts/secret_scan.py")
        scan_text("git history", hist, secrets, findings)
    tracked_env = [f for f in files if f.endswith(".env") or (Path(f).name.startswith(".env") and not f.endswith(".env.example"))]
    findings += [f"{f}: .env file would be published" for f in tracked_env]
    print(f"secret scan: {n} files, history={'yes' if a.history else 'no'}, {len(secrets)} local secret values checked")
    for f in sorted(set(findings)):
        print("FINDING", f)
    print("RESULT:", "FAIL" if findings else "PASS")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
