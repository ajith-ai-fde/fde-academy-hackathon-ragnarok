"""Runtime settings. Everything comes from the environment; nothing here is secret."""
import os
from datetime import date
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent


def _load_dotenv() -> None:
    """Read app/.env if present. A variable already set in the environment wins (the hidden test sets DATA_DIR)."""
    env = APP_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        key, eq, val = line.strip().partition("=")
        if eq and key and not key.startswith("#") and val.strip():
            os.environ.setdefault(key.strip(), val.strip())


_load_dotenv()


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR") or ROOT_DIR / "data").resolve()


def documents_dir() -> Path:
    return data_dir() / "documents"


def db_path() -> Path:
    return data_dir() / "database" / "lanesure_claims.db"


def index_dir() -> Path:
    """Built evidence index. Lives outside DATA_DIR so the source snapshot stays untouched."""
    return Path(os.environ.get("INDEX_DIR") or ROOT_DIR / ".index").resolve()


def business_date() -> date:
    """The scenario's 'today'. DATA.md fixes it at 18 December 2026; BUSINESS_DATE overrides for tests."""
    raw = os.environ.get("BUSINESS_DATE", "2026-12-18")
    return date.fromisoformat(raw)


def state_db_path() -> Path:
    return Path(os.environ.get("STATE_DB_PATH") or ROOT_DIR / ".state" / "desk.sqlite3")


def model_mode() -> str:
    """local (default): no external model calls. free: allowlisted free OpenRouter model, optional."""
    return os.environ.get("MODEL_MODE", "local").strip().lower()


def synthetic_demo() -> bool:
    """The kit's POST /ask trusts the caller's user object. Only allowed on synthetic data."""
    return os.environ.get("SYNTHETIC_DEMO", "1") == "1"
