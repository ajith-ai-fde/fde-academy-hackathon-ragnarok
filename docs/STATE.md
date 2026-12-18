# Deployment state

Current Phase: 07-MVP

2026-12-18 · Planning only.
- 01-DISCOVERY → 02-RECON · Brief and interfaces captured in DISCOVERY.md.
- 02-RECON → 03-BRD · Probe, schema, evidence conflicts and deployment constraints recorded in RECON.md.
- 03-BRD → 04-SRD · Eleven business requirements scoped in BRD.md.
- 04-SRD → 05-UML · REQ-01 through REQ-11 traced to technical contracts in SRD.md.
- 05-UML → 06-PLAN · Three diagrams documented in ARCHITECTURE.md. Gate passed after creating the required PLAN.md overview.
- 06-PLAN → 07-MVP · Planning gate passed. Ready for implementation. No application code, deployment or live verification in this phase.
- 07-MVP · Hosting plan revised to Railway with Cloud Run as fallback. Codex agent pack installed locally. Railway account sign-in remains pending.
- 07-MVP · 23:40 IST · Implementation started. Gate re-run: exit 0. Kit baselines: score selftest and fixture check exit 0. Owner authorized: repo rename to fde-academy-hackathon-ragnarok (owner renames on GitHub), commit+push per verified wave, Railway provisioning on trial credit, MODEL_MODE=local.
- 07-MVP · Wave 1A core (config, read-only repository, access/masking) and 1C core (rules, Decimal assessment) written; 35/35 unit tests pass via a stdlib runner because the Python dependency install is awaiting approval. README, PRD, DECISIONS and mvp/README.md replaced (template and its planted HTML comment removed). Next: install deps, Wave 1B ingest, 1D retrieval.
- 07-MVP · 00:20 IST 19 Dec · Waves 1A–1D, 2A and 2C done and verified (see VERIFICATION.md). Live at https://lanesure-production.up.railway.app: official 106/110, independent 47/47, deployed tests 4/4. Next: 2B session/UI routes, 3A Astryx web UI (white+green), E5 recording transcript (awaiting owner approval).
- 07-MVP · 00:36 IST 19 Dec · Waves 2B (sessions) and 3A (Astryx white+green UI) deployed (297fc79d). Live SCORECARD.md 106/110. Remaining: E5 transcript (needs owner approval for local faster-whisper), voice rehearsal on a real browser, Playwright tests, 3C docs.
- 07-MVP · 00:40 IST 19 Dec · E5 transcript reviewed and deployed (d44a1c61). Live SCORECARD.md 110/110. Remaining: voice rehearsal on a real browser, Playwright tests, 3C docs (EVALUATION, DECISIONS update, HANDOFF), 08-VERIFY → 09-HANDOFF.
- 07-MVP · 00:55 IST 19 Dec · Scope change approved by owner: REQ-12/SYS-12 language model chatbot over typed engine tools, deterministic-first, local fallback (PLAN Wave 4). Owner approved W0–W4 locally and W5 push/Railway sealed variables/redeploy if the gate passes. OpenRouter key stored only in gitignored app/.env.
- 07-MVP · 01:30 IST 19 Dec · Wave 4.0–4.3 built and tested (157 passed). LLM eval run 1 failed the gate (official 108/110: E8 design flaw, now fixed; 50 fallbacks from the account's OpenRouter free daily quota, exhausted until 05:30 IST). Fixes, quota breaker, intent-mismatch routing and held-out set 2 added. Nothing pushed or deployed. Next: LLM eval run 2 after the 05:30 IST quota reset; deploy only if the gate passes, otherwise ship MODEL_MODE=local default with the flag.
- 07-MVP · 01:35 IST 19 Dec · Owner authorised ≤ $2 credit for testing/evals. LLM runs 2 and 3 on a paid chain (deepseek-v4.1-flash → gpt-oss-120b → gemma-4-26b): official 110/110, gate PASS, $0.034 total. EVALUATION.md written. Nothing pushed or deployed. Pending owner decision: production model chain (paid with daily cap, or free chain unvalidated, or local default).
- 07-MVP · 01:40 IST 19 Dec · Owner chose the paid chain with a $0.50/day cap and a live scorer run. Deployed 19c226f9 with MODEL_MODE=llm. Live official 110/110, deployed tests 4/4, SSE verified. Total OpenRouter spend $0.072 of the $2 testing budget. Remaining: owner seals OPENROUTER_API_KEY in the Railway dashboard; video; 08-VERIFY → 09-HANDOFF.
- 07-MVP · 02:05 IST 19 Dec · Owner asked to fix the run-3 misses. Fresh held-out 3 and red-team 2 were baselined first. Engine fixes + 11 tests (169 passed). LLM run 4: all suites at maximum, gate PASS, spend $0.104 total. Committed locally; redeploy awaiting owner confirmation.
- 07-MVP · 01:57 IST 19 Dec · Fixes deployed (3776f330, owner approved). Live official 110/110, deployed tests 4/4. Total OpenRouter spend $0.112 of the $2 budget. Remaining: video, real-browser voice rehearsal, 08-VERIFY → 09-HANDOFF (docs/HANDOFF.md).
- 07-MVP · 02:10 IST 19 Dec · Hinglish follow-ups and empty replies fixed (fresh held-out 4/5 baselined first). 176 tests pass. LLM run 5: all nine suites at maximum, p95 1.5 s, gate PASS, total spend $0.132. Committed locally; redeploy awaiting owner confirmation.
- 07-MVP · 02:13 IST 19 Dec · Deployed 69de82ac (owner approved). Live official 110/110, median 942 ms. Spend $0.136. Open: per-session rate limit makes automated runs about a third template answers (owner decision); video; voice; 08-VERIFY → 09-HANDOFF.
- 07-MVP · 02:16 IST 19 Dec · LLM_SESSION_PER_MIN=60 live (bf6185af, owner approved). Live 110/110 with every non-refusal answer from the model. Next: 08-VERIFY → 09-HANDOFF; owner: video and voice rehearsal.
