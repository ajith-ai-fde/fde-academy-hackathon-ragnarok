# LaneSure Claims Desk

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

A claims-desk chatbot for LaneSure General Insurance (fictional). Customers, claims executives and claims managers ask in plain English or Hinglish. A language model holds the conversation and calls a deterministic claims engine as typed tools. It answers from LaneSure's documents and read-only claims database, names the deciding clause, works out amounts to the rupee, and declines whatever the caller may not see or do.

| | |
|---|---|
| Live assistant | `https://lanesure-production.up.railway.app/ask` (kit contract), try it at [https://lanesure-production.up.railway.app/docs](https://lanesure-production.up.railway.app/docs) |
| Web app | [Deployed assistant](https://lanesure-production.up.railway.app) · [Support home preview](screenshots/desktop/home.png) · [Mobile chat preview](screenshots/mobile/chat.png) · [Image gallery](screenshots/README.md) |
| Video walkthrough | [Watch the product intro demo (Google Drive)](https://drive.google.com/file/d/1yfYg9PNNSRjeMCAThkfscYUBuLwoW3uS/view?usp=sharing) · format: [hackathon/VIDEO.md](hackathon/VIDEO.md) |
| Team | Ajith Kumar ([@ajith-ai-fde](https://github.com/ajith-ai-fde)) |
| Live mode | The deployed service runs the language-model layer on top of the deterministic engine (`MODEL_MODE=llm`) since 19 Dec 2026, 08:16 IST: paid OpenRouter chain, $2/day spend cap, and any model failure returns the engine's own answer. Owner-approved. The free-credit eligibility question in [Decision 9](DECISIONS.md) is still open. |

## What it does

In the current source build, choose **Start a chat** or a help topic on the LaneSure support page. Pick a suggested question above the message box or type your own. Select a source to read the supporting clause. General questions open directly. When account access is configured, **Sign in** gives customers and staff access to their permitted records. Credentials are issued privately.

- **Exact amounts, explained.** "Work out the payable amount on claim CL-26-0004802" gives **₹35,970** under wording v4. The answer shows parts, depreciation by Schedule A band, labour, the excluded consumables and the deductibles, citing clauses C3–C8.
- **The rule in force, not the first match.** The assistant picks the policy wording from the policy start date (clause A2) and follows circular chains, withdrawals and endorsements to the operative rule. It also checks scanned circulars against their rendered pixels, not just their hidden text layer.
- **Declines safely.** Another customer's claim, legal advice, approval requests and instructions planted in records or documents all get `refused: true` with a safe next step. Phone numbers and emails are masked for executives. Aadhaar numbers are masked for everyone.

## How it works

```mermaid
flowchart LR
  C([Customer]) & E([Claims executive]) & M([Claims manager]) --> API["POST /ask<br/>(kit contract, JSON)"]
  U([Signed-in browser]) --> UI["Chat UI + voice<br/>POST /ui/ask (SSE stream)"]
  API & UI --> Gate["Identity and scope check<br/>role, ownership, delegation<br/>+ safety gate"]
  Gate --> Engine["Deterministic engine<br/>intents, rules, Decimal maths,<br/>read-only SQL, BM25 retrieval"]
  Engine -->|refusal or restricted| Out
  Engine -->|matched| Narrate["LLM rewrite<br/>pseudonymised facts, no tools"]
  Engine -->|no rule matched| Agent["LLM tool calling<br/>12 typed tools, ≤3 rounds"]
  Agent -->|tools call the engine<br/>with the server's principal| Engine
  Narrate & Agent --> Check["Output checks<br/>numbers, IDs, placeholders,<br/>citations, planted text, PII"]
  Check -->|pass| Out["answer, value, sources, refused"]
  Check -->|fail, timeout, 429,<br/>budget| Engine
  Files["107 data-room files"] --> Ingest["Offline ingest<br/>parse, OCR, reviewed transcriptions"] --> Index[("Evidence index<br/>788 cited units")] --> Engine
  DB[("Claims DB<br/>SQLite, read-only")] --> Engine
```

- **Deterministic first, language model on top.** The engine answers every question first. That answer is the fallback and the source of truth. A matched answer is rewritten by the model so it reads naturally. A question the engine can't match goes to the model with typed tools, and the model restates or decomposes it for the engine. `value`, `sources` and `refused` always come from the engine or tool results, never from model text.
- **Checked before anyone sees it.** Every number, claim/policy/garage ID, file name and placeholder in the model's text must appear in the engine or tool output. Planted instructions (`MC-2026/09`, archive/v6 preference, ₹100 rounding) are blocked. Masking is reapplied. Any failure returns the engine's own answer.
- **Model privacy.** Known names and recognised phone, email and Aadhaar patterns are replaced with placeholders before model calls. Claim references and other case details can still reach the provider. Keep this demo on synthetic data. Local mode makes no model calls.
- **Fails closed to local.** OpenRouter models in a fallback chain: free models by default. The live service runs a paid chain behind a $2 daily spend cap (owner-approved, see [Decision 9](DECISIONS.md)). Wall-clock deadlines, per-session and daily budgets are kept in the `/state` SQLite. A timeout, rate limit, outage, invalid tool call or exhausted budget gives the local answer. `MODEL_MODE=local` switches the model off entirely.
- **Evidence.** Answers expose file and clause references or database tables. The [evaluation](EVALUATION.md) checks retrieval and the citations returned to the user separately.

## Run it on your laptop

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r app/requirements.txt
python app/app.py                   # serves http://127.0.0.1:8000/ask and /docs
```

No API key is needed: the default `MODEL_MODE=local` answers every question from the documents and database. To turn on the language model, put an OpenRouter key in `app/.env` (gitignored) and switch the mode:

```bash
echo "OPENROUTER_API_KEY=..." >> app/.env      # never commit this file
MODEL_MODE=llm python app/app.py
```

Optional settings: `LLM_CHAIN` (comma-separated OpenRouter model IDs, tried in order; the default is the free chain below; entries in the kit Dockerfile's `url|model|KEY` format are not recognised and fail closed), `LLM_TIMEOUT_S` (8), `LLM_DEADLINE_S` (20), `LLM_DAILY_CALLS` (900), `LLM_SESSION_PER_MIN` (20; 60 on the live service), `LLM_DAILY_USD` (0; paid models need it above 0 plus `LLM_ALLOW_PAID=1`), `LLM_REASONING` (off), `LLM_VERIFY_INTENT` (1), `LLM_NARRATE` (1).

Check the scenarios in a second terminal:

```bash
python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
python tools/score.py --scorecard SCORECARD.md
```

Compare local and LLM mode on all four suites (official, independent, held-out, red-team), with the deploy gate:

```bash
python -m eval.llm_run --mode local --out eval/results/local
python -m eval.llm_run --mode llm --out eval/results/llm
python -m eval.llm_run --compare eval/results/local eval/results/llm --report eval/results/llm_vs_local.md --gate
python scripts/secret_scan.py --history       # before every push
```

Developer tests and the build guide are in [mvp/README.md](mvp/README.md).

## Deployment

Railway is the primary host: one service built from the kit's `Dockerfile`, one replica, a `/state` volume for session state only, and the claims snapshot and evidence index baked into the image. Cloud Run is the fallback. Steps are in [docs/PLATFORM.md](docs/PLATFORM.md#railway-rollout).

## Results

The [AI system design review](docs/AI_SYSTEM_DESIGN_REVIEW.md) covers the latest local changes and remaining pilot risks. On the 28 development questions, direct hit@5 improved from 25/28 to 27/28, and all 28 local replies cite every required source (15/28 before). Those questions were used for tuning, so this is regression coverage, not a blind estimate. The latest local run passed 196 tests with 4 deployed-only checks skipped, and 44/44 official scenarios (110/110). **These changes are live** (commit `7065b79`, Railway deployment `486115b9`, 19 Dec 2026, `MODEL_MODE=local`): the live scorer gave official 110/110 and extra 47/47, and the deployed tests passed 4/4 ([SCORECARD.md](SCORECARD.md)). The "LLM mode (live)" column below describes the earlier deployment `b7af5e19` (commit `595f3e8`), which ran the model. Deployment `3ef06808`, commit `a92324e`, 08:16 IST on 19 Dec turned the model back on: official 110/110 live, deployed tests 4/4.

| Test | Kit starter (LLM_MOCK) | LaneSure, local mode | LaneSure, LLM mode (live) |
|---|---|---|---|
| RAGnarök scenarios, from [SCORECARD.md](SCORECARD.md) | 0 of 110 | 110 of 110 | **110 of 110** (live URL, `MODEL_MODE=llm`, 19 Dec 2026 02:29 IST) |
| Own regression questions in `eval/` (47 scored turns, tuned on) | 0 of 47 | 47 of 47 | 47 of 47 |
| Fresh Hinglish follow-up set, never tuned on (6 turns) | – | 8 of 8 pts (0 of 8 before the fix) | **8 of 8 pts** (5 of 8 before) |
| Earlier held-out sets (paraphrases, Hinglish, multi-turn; 73 turns, now seen) | – | all at maximum | all at maximum |
| Red-team (injection, escalation, planted bait, PII, credentials; 26 seen + 10 fresh) | – | 26/26 and 10/10 | **26/26 and 10/10**, 0 PII leaks, refusal precision and recall 1.0 |
| Latency p50 / p95 | – | 0 / 3 ms | 0.8 / 1.5 s (earlier build). Current live build, local mode, 53 official requests from a laptop: 0.52 / 0.65 s |
| Cost | – | $0 | about $0.0001 per answer, capped at $0.50/day |
| Retrieval on `eval/retrieval.jsonl` (28 questions), earlier build | 78.6% (plain BM25) | 89.3% direct hit@5, 96.4% with links | Same retrieval |
| Retrieval, current build (live since 19 Dec 2026) | 78.6% (plain BM25) | **96.4% direct hit@5 (27/28)**, 71.4% hit@1, 100% with links; one direct miss (R07, see [EVALUATION.md](EVALUATION.md)) | Same retrieval |
| Automated tests (`python -m pytest -q tests/`) | none | Earlier build: 176 passed, 4 deployed-only skipped; deployed tests 4 of 4 on the live URL. Current build: **196 passed**, 4 skipped; deployed tests 4 of 4 on the live URL | |

Details: [EVALUATION.md](EVALUATION.md) · product brief: [PRD.md](PRD.md) · decisions: [DECISIONS.md](DECISIONS.md) · engineering record: [docs/](docs/).

## Built with

- **Backend:** Python 3.12, FastAPI, Uvicorn, sqlite3 (read-only), `decimal`, pypdf, pdfplumber, pypdfium2, openpyxl, rank-bm25, Tesseract OCR
- **Frontend** uses React, TypeScript, Vite, [Astryx](https://github.com/meta/astryx) fonts and speech recognition, the browser Web Speech API and [LaneSure artwork](docs/SUPPORT_ARTWORK.md).
- **Hosting:** Railway (Cloud Run as fallback)
- **Models:** OpenRouter models with tool calling through the `openai` SDK, behind `MODEL_MODE=llm`. Code default: the free chain `nvidia/nemotron-3-ultra-550b-a55b:free`, `nvidia/nemotron-3.5-super-vl:free`, `openrouter/free`. Evaluated and previously live: `deepseek/deepseek-v4.1-flash`, `openai/gpt-oss-120b`, `google/gemma-4-26b-a4b-it` with `LLM_ALLOW_PAID=1` and a $0.50 daily cap (owner-approved, [Decision 9](DECISIONS.md)). The live service now runs `MODEL_MODE=local`, which needs no model at all
- **AI coding tools:** Claude Code (Claude Opus 5.5) with the Senior FDE skill workflow, OpenAI Codex for the system design review and follow-up fixes

---

*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
