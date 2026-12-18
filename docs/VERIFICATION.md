# Verification log · planning baseline

**Scope on 18 December 2026 IST** — executed checks on project specifications, benchmark inputs and read-only kit facts only. The application remains at the starter revision. No product requirements are marked as passed.

| Command executed from repository root | Observed result |
|---|---|
| `python3 skills/senior-fde-recon/scripts/probe_env.py` | Found app/requirements.txt and the three environment variable names recorded in RECON.md. |
| `python3 skills/senior-fde-mvp/scripts/validate_spec.py --target-phase 07-MVP` | Exit 0. 11 requirements traced, PLAN.md present and 3 diagram headers validated. This check does not render Mermaid. |
| `python3 tools/score.py --selftest` | Exit 0, selftest passed. This exercises the supplied scorer. |
| `python3 eval/check_fixtures.py` | Exit 0. 53 official turns in 44 groups, 48 added turns in 47 groups. 28 retrieval inputs including 11 text PDFs, 5 scans, 3 images, 2 audio, 3 spreadsheets, 3 Word and 1 Markdown question. Validated principal membership, source filenames and selected DB expectations. |

## Additional read-only checks
- Read all ten participant-pack pages with PDFKit. Compared the rendered first pages of circulars 41 and 44 and the 2027 rate addendum to extracted text. The visible executive limit of ₹1,00,000 in circular 44 conflicts with a hidden text value. The rendered future table gives 25% for fibreglass. X26/X27 and X15 exercise those findings.
- Queried SQLite with mode=ro. The status referred has 70 records. Settled claims by loss city Pune total 78. Recomputed two estimates in a standalone Python Decimal probe using selected Schedule A/B rates and claim_items. For CL-26-0004802, 37,500 − 6,030 + 6,000 − 1,500 = 35,970. For CL-26-0001016, 33,800 − 12,430 + 4,700 − 1,000 = 25,070. These are checks of reference inputs, independent of any future assessment implementation.

## Railway workstation checks · 18 December 2026

The [Railway rollout](PLATFORM.md#railway-rollout) is the primary deployment plan. The workstation check covered Codex only.

- `railway --version` returned 5.90.8. `railway skills install --agent codex` installed the official use-railway skill. Its SKILL.md and reference directory were present.
- `railway mcp install --agent codex` succeeded. `codex mcp get railway` reported an enabled stdio entry using `railway mcp`. The CLI reported no signed-in session on `railway whoami`. Authenticated MCP calls and Railway account limits remain unverified.
- The 07-MVP gate, skill trigger suite (11 positives and 7 negatives), offline fixture checks, local document links and zsh syntax checks on the rollout snippets passed. No Railway project was provisioned and no application was deployed.

## Required evidence after implementation
Use [TESTING.md](TESTING.md). Record the commit and service revision, environment, corpus and index versions, exact commands and actual outputs. Include a trace for each REQ/SYS pair, unauthorized cross-session replay, unchanged database checksum, quota and outage behavior, source-grounded results, evidence quality, measured cold/warm timing and user-visible voice demonstration. Confirm media locators against the files. No API score, recall, UI behavior, voice result, model availability for this account or hosting entitlement has been verified yet.

## Implementation evidence · 19 December 2026 (IST)

Environment: macOS workstation, Python 3.12 venv (uv), Tesseract 5.5.5. Index fingerprint 9ead2069bd05e5850e8f (782 units from 107 files: 95 accepted, 7 quarantined, 2 restricted metadata-only, 3 unreadable). Business date 2026-12-18. MODEL_MODE=local (no model calls).

| Wave | Command | Actual result |
|---|---|---|
| 1B | `python -m app.ingest --verify` | 32/32 checks passed. The two restricted files have 0 indexed chunks. |
| 1D | `python eval/retrieve.py` | hit@1/hit@5 on 28 retrieval inputs: bm25 35.7%/71.4%, hybrid 57.1%/82.1%, linked 57.1%/89.3%. Misses: 2 audio inputs (recording not transcribed), 1 SOP section 2. |
| 2A | `python -m pytest -q tests/` | 76 passed, 4 skipped (deployed tests without --base-url). |
| baseline | Kit starter (commit d6c4736) with LLM_MOCK=1, `tools/runner.py` + `tools/score.py` | Official 0/110, independent 0/47. The starter returns passages with value null. |
| 2A | Local server, official suite | 106/110 (L1 7/7, L2 28/28, L3 51/51, L4 20/24). Miss: E5 (recorded-call date needs the WAV transcript). |
| 2A | Local server, independent suite (eval/key.jsonl) | 47/47. Note: 21 misses on the first run were fixed in code (hypothetical rule turns, yes/no phrasing, credential and portfolio refusals, bulletin correction citation), so this suite is no longer held out. |
| 2C | `python scripts/stage.py --out .build/service` | 144 files, 11.5 MB, no secrets, tests, docs or local state (tests/test_stage.py). |
| 2C | `docker build -t lanesure:check .build/service`, run with PORT=8080 | /readyz ready, index loaded in 0.0 s (no rebuild), memory 48–61 MiB. Official 106/110, independent 47/47, tests/test_deployed.py 4 passed. |
| 2C | `railway up .build/service --path-as-root --service lanesure --ci` | Deployment 98f0860b-6ee0-425c-b245-5e7c2aa40567 SUCCESS at 00:17:59 IST. Project lanesure (5c217e03…), service lanesure (c430e9be…), volume at /state, one replica, health check /readyz. |
| 2C | Live https://lanesure-production.up.railway.app | /readyz ready (state_store sqlite, model_mode local). tests/test_deployed.py 4 passed. Official 106/110 in 29 s for 53 turns. Independent 47/47. |

Disclosure: answering E7a (a manager asking for an SIU finding) runs app/restricted.py, which decrypts the SIU PDF in memory for a verified Claims Manager, with the password read from the IT export at request time. Neither the password nor the plaintext is stored, logged or indexed. This path ran during the local, Docker and live scorer runs. Rollback target: redeploy a previous Railway deployment from `railway deployment list`.

### Wave 2B / 3A · 00:35 IST

| Check | Actual result |
|---|---|
| `python -m pytest -q tests/` | 95 passed, 4 skipped. Includes tests/test_session.py (cookie flags, CSRF, origin, rate limit, rotation, idle expiry, sign-out revocation, fail-closed without state, state outside claims data), tests/test_privacy.py (DB SHA-256 unchanged after a session, no full phone or Aadhaar for an executive, restricted files never excerpted). |
| `npm --prefix web run build` | tsc and Vite build passed. Output in app/static (CSS 386 kB, JS 732 kB before gzip). |
| Browser check (agent-browser, local) | Sign-in, executive estimate for CL-26-0004802 (₹35,970, breakdown reconciles, clause C8 evidence opens), Pune daily trend (11 = SQL 2+2+2+5 over 12–18 Dec, zero days filled), guest policy answer "No" with N2 evidence, guest refused a claim with no chips, mobile at 390 px single column. Session survived a server restart. Screenshots in screenshots/. |
| Defect found by the browser check | "How many losses were reported each day…" fell through to not_found because the count route required the word "claims". Fixed and regression-tested. |
| `python scripts/stage.py --require-ui`, `railway up` | 159 files, 12.7 MB. Deployment 297fc79d-3934-4003-9685-76783018a615 SUCCESS at 00:32 IST. Previous deployment kept as rollback target. |
| Live HTTPS session check | Guest session cookie set, /ui/ask answered, forged Origin gave 403. tests/test_deployed.py 4 passed. |
| Live official suite → SCORECARD.md | 106/110 (43 of 44 handled). Only miss: E5 (recorded call not transcribed). |

Not yet verified: voice input and speech on a real browser and microphone (headless browser has no microphone), Playwright suite (web/tests not written), password logins on the live site (AUTH_CONFIG set as a sealed variable; tested locally with the same code).

### E5 · helpline recording · 00:39 IST

- Owner approved local transcription. `faster-whisper` (base.en, CPU int8) installed in the venv. Its PyAV decoder failed (`open() got an unexpected keyword argument 'metadata_errors'`), so app/ingest/media.py now decodes 16-bit PCM WAV with the stdlib `wave` module. The 79.6 s recording gave 9 segments.
- Facts cross-checked against the database before use: CL-26-0003158 assessed (intimated 3 Sep 2026), registration MH01FL3631, policyholder Rajesh Mehta; 9 Dec 2026 is a Wednesday. No grievance row exists, so the call is the only record of the complaint. Reviewed entry keyed by SHA-256 0d3e18f8… in app/ingest/reviewed.json. Runtime needs no speech model.
- `python -m app.ingest --verify` 32/32; 96 accepted files, 788 units. pytest 95 passed. Retrieval hit@5 96.4% (linked).
- Deployment d44a1c61-7478-40c1-b4b3-d9d8393ae485 SUCCESS 00:38 IST. tests/test_deployed.py 4 passed. Live official suite → SCORECARD.md: **110 of 110** (44 of 44 handled). Independent suite 47/47 locally.
