# Build guide · LaneSure Claims Desk

There is one implementation. The service lives in [`app/`](../app) (entry point `app/app.py`, kept from the kit) and the web UI in [`web/`](../web), built into `app/static/`. This folder only holds the build guide, so there is no competing copy of the code.

## Prerequisites

- Python 3.12 (the kit's Dockerfile uses `python:3.12-slim`)
- Node 20+ for the web UI
- Optional locally: Tesseract and Poppler for the OCR fallback (`brew install tesseract poppler`). The container installs Tesseract itself.

## Install and run

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r app/requirements.txt -r requirements-dev.txt
python -m app.ingest --verify       # builds .index/ from DATA_DIR/documents and checks reviewed rule values
python app/app.py                   # http://127.0.0.1:8000/ask, /docs, /healthz, /readyz
```

Web UI (after Wave 3):

```bash
npm --prefix web ci && npm --prefix web run build   # outputs to app/static/
```

## Tests, by wave

| Wave | Command |
|---|---|
| 1A foundation | `python -m pytest -q tests/test_repository.py tests/test_access.py` |
| 1B evidence register | `python -m app.ingest --verify && python -m pytest -q tests/test_ingest.py` |
| 1C calculations | `python -m pytest -q tests/test_assessment.py tests/test_events.py` |
| 1D retrieval | `python -m pytest -q tests/test_retrieval.py && python -m eval.retrieve --variants bm25,hybrid,linked --questions eval/retrieval.jsonl` |
| 2A API | `python -m pytest -q tests/test_api.py tests/test_dialogue.py` |
| Kit scenarios | `python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl && python tools/score.py --scorecard SCORECARD.md` |
| Own regressions | `python tools/runner.py --url http://127.0.0.1:8000/ask --questions eval/questions.jsonl --out .build/extra.jsonl && python tools/score.py --key eval/key.jsonl --answers .build/extra.jsonl` |

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | 8000 | Listen port (Railway injects it) |
| `DATA_DIR` | `./data` | Folder holding `documents/` and `database/` |
| `INDEX_DIR` | `./.index` | Built evidence index, outside `DATA_DIR` |
| `BUSINESS_DATE` | `2026-12-18` | The scenario's "today" |
| `MODEL_MODE` | `local` | `local` makes no external calls. `free` uses an allowlisted free model for ambiguous phrasing only |
| `STATE_DB_PATH` | `./.state/desk.sqlite3` | Session and dialogue state (`/state/desk.sqlite3` on Railway) |
| `SYNTHETIC_DEMO` | `1` | Enables the kit's trust-the-envelope `/ask` adapter. Synthetic data only |
