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
