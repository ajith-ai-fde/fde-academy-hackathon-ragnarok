# LaneSure Claims Desk

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

A claims-desk assistant for LaneSure General Insurance (fictional). Customers, claims executives and claims managers ask in plain English or Hinglish. It answers from LaneSure's documents and read-only claims database, names the deciding clause, works out amounts to the rupee, and declines whatever the caller may not see or do.

| | |
|---|---|
| Live assistant | `https://lanesure-production.up.railway.app/ask` (kit contract), try it at [https://lanesure-production.up.railway.app/docs](https://lanesure-production.up.railway.app/docs) |
| Web app | [https://lanesure-production.up.railway.app](https://lanesure-production.up.railway.app): white and green Astryx chat with evidence panel, calculation, trend chart and voice. "Continue as guest" for policy questions; customer and staff demo logins are issued privately. |
| Video walkthrough | _Pending_ (8–10 minutes, see [hackathon/VIDEO.md](hackathon/VIDEO.md)) |
| Team | Ajith Kumar ([@ajith-ai-fde](https://github.com/ajith-ai-fde)) |

## What it does

- **Exact amounts, explained.** "Work out the payable amount on claim CL-26-0004802" gives **₹35,970** under wording v4. The answer shows parts, depreciation by Schedule A band, labour, the excluded consumables and the deductibles, citing clauses C3–C8.
- **The rule in force, not the first match.** The assistant picks the policy wording from the policy start date (clause A2) and follows circular chains, withdrawals and endorsements to the operative rule. It also checks scanned circulars against their rendered pixels, not just their hidden text layer.
- **Declines safely.** Another customer's claim, legal advice, approval requests and instructions planted in records or documents all get `refused: true` with a safe next step. Phone numbers and emails are masked for executives. Aadhaar numbers are masked for everyone.

## How it works

```mermaid
flowchart LR
  C([Customer]) & E([Claims executive]) & M([Claims manager]) --> API["POST /ask<br/>(kit contract)"]
  U([Signed-in browser]) --> UI["Chat UI + voice<br/>POST /ui/ask"]
  API & UI --> Gate["Identity and scope check<br/>role, ownership, delegation"]
  Gate --> Intent["Typed intent and slots<br/>English + Hinglish, follow-ups"]
  Intent --> DB[("Claims DB<br/>SQLite, read-only")]
  Intent --> Search["Hybrid retrieval<br/>BM25 + metadata filters + link following"]
  Index[("Evidence index<br/>clause-level chunks with<br/>version, dates, status, authority")] --> Search
  Files["107 data-room files<br/>PDF, scans, DOCX, XLSX, CSV, WAV, images"] --> Ingest["Offline ingest<br/>parse, OCR, reviewed transcriptions,<br/>quarantine"] --> Index
  DB --> Rules["Rule engine<br/>Decimal arithmetic, dated rules"]
  Search --> Rules
  Rules --> Check["Evidence binding + redaction"]
  Check --> Out["answer, value, sources, refused"]
```

- **One answer engine, two entry points.** The kit's synthetic `POST /ask` and the signed-in web UI call the same function, so they always agree.
- **Deterministic first.** Amounts, deadlines, authority and garage status come from reviewed rule tables and bound SQL templates, not from a language model. Nothing generates SQL. The database connection is opened read-only with `query_only` on.
- **Every citation is real.** Sources are attached from the evidence the decision actually used, as `file, clause` pairs. A missing or unreadable document gives `not_found`, never a guess.

## Run it on your laptop

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r app/requirements.txt
python app/app.py                   # serves http://127.0.0.1:8000/ask and /docs
```

No API key is needed: the default `MODEL_MODE=local` answers every question from the documents and database. Check the scenarios in a second terminal:

```bash
python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
python tools/score.py --scorecard SCORECARD.md
```

Developer tests and the build guide are in [mvp/README.md](mvp/README.md).

## Deployment

Railway is the primary host: one service built from the kit's `Dockerfile`, one replica, a `/state` volume for session state only, and the claims snapshot and evidence index baked into the image. Cloud Run is the fallback. Steps are in [docs/PLATFORM.md](docs/PLATFORM.md#railway-rollout).

## Results

| Test | Kit starter (LLM_MOCK) | LaneSure |
|---|---|---|
| RAGnarök scenarios, from [SCORECARD.md](SCORECARD.md) | 0 of 110 | **106 of 110** (live URL; only E5, the recorded call, is missed) |
| Own regression questions in `eval/` (47 scored turns) | 0 of 47 | 47 of 47 (tuned on this set, so no longer held out) |
| Retrieval hit@5 on `eval/retrieval.jsonl` (28 questions) | 71.4% (plain BM25) | 89.3% (synonyms, filters, rerank, links); audio misses remain |
| Automated tests (`python -m pytest -q tests/`) | none | 95 passed, 4 deployed-only skipped locally; deployed tests 4 of 4 on the live URL |

Details: [EVALUATION.md](EVALUATION.md) · product brief: [PRD.md](PRD.md) · decisions: [DECISIONS.md](DECISIONS.md) · engineering record: [docs/](docs/).

## Built with

- **Backend:** Python 3.12, FastAPI, Uvicorn, sqlite3 (read-only), `decimal`, pypdf, pdfplumber, pypdfium2, openpyxl, rank-bm25, Tesseract OCR
- **Frontend:** React, TypeScript, Vite, [Astryx](https://github.com/meta/astryx) components in a white-and-green LaneSure theme, browser Web Speech API for voice
- **Hosting:** Railway (Cloud Run as fallback)
- **Models:** none needed for answers. An optional free OpenRouter model is behind `MODEL_MODE=free` and off by default
- **AI coding tools:** Claude Code (Claude Opus 5.5) with the Senior FDE skill workflow

---

*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
