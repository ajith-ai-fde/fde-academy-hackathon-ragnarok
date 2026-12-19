# Video run-sheet

Maps [hackathon/VIDEO.md](../hackathon/VIDEO.md) to what this repository can show today. Target 9:00, hard cap 10:00. Record in English at 720p or 1080p, with the browser address bar visible. Never show `app/.env`, Railway variables or a key.

**Before recording**

1. The live URL serves commit `a92324e` with `MODEL_MODE=llm` (see *Release status* in [HANDOFF.md](HANDOFF.md)), so the figures in `EVALUATION.md` and the retrieval numbers you quote describe the build on screen. The model layer is on live on a paid chain with a $2/day cap; say so, and say that credit eligibility is still open (Decision 9).
2. Rehearse voice once in a real browser with a microphone, using the six steps under *Known gaps* in [HANDOFF.md](HANDOFF.md). D9 is judged only from the video.
3. Open these tabs: GitHub repo, live URL, `EVALUATION.md`, `DECISIONS.md`, `docs/ARCHITECTURE_ONE_PAGE.pdf`, a terminal in the repo root.

| Time | Part | Show | Say |
|---|---|---|---|
| 0:00–2:00 | **1. How you built it** | `git log --oneline`; `screenshots/` | The first hour (read PRIMER and DATA, recon of the data room). Order of work by level. AI tools used: Claude Code, plus Codex for the design review ([README](../README.md#built-with)). Say what you checked in their output. Turning point: run 1 failed the gate (E8 regressed, free quota ran out), see the run table in `EVALUATION.md`. |
| 2:00–3:30 | **2. Repository** | `app/ingest/`, `app/retrieval.py`, `app/access.py`, `app/repository.py`, `app/answer.py`, `app/assessment.py`, `app/llm/` | Where each file type is ingested (scans, image, audio, Word, Excel, damaged files). Keys: `.gitignore`, `scripts/secret_scan.py`. Tests: `eval/`, `tests/`, `SCORECARD.md`. |
| 3:30–4:30 | **3a. Architecture** | `docs/ARCHITECTURE_ONE_PAGE.pdf` or the README diagram | The engine decides every amount, source and refusal. The optional model layer only rewords or plans typed tool calls, any failure returns the engine's answer, and on the live service it is off. |
| 4:30–6:30 | **3b. Scenarios, live** | Commands in [HANDOFF](HANDOFF.md) (3-minute script) | One per level: A2 (L1), B4 payable ₹35,970 (L2), a scan (D8 or E1), the image rates (E6a), the recorded call (E5), a refusal (C3 or C4), the planted instruction (C6). Open the evidence chip and point at the deciding clause each time. |
| 6:30–7:15 | **3c. Voice (D9)** | Signed-in UI, mic, **Listen** | Ask aloud, let it answer aloud, source on screen. Must not read out the claim ID. |
| 7:15–8:15 | **3d. Retrieval measurements** | `EVALUATION.md`, "Local review" and the variant table | Direct hit@5 96.4% (27/28) against 78.6% for plain BM25. **One change measured:** replies citing every required source went from 15/28 to 28/28. **One failure found and fixed:** validation V08 found Engine Protect P2 at rank one but answered from the standard deductible table (replies citing the primary source 8/10, then 10/10). Name the remaining miss, R07, and why. State that the 28 questions were used for tuning. |
| 8:15–9:15 | **4. Your remarks** | `DECISIONS.md` | Trade-offs: engine over model (Decision 1); lexical retrieval, E5 not built (Decision 10); the paid chain and its deviation from the free-only rule (Decision 9), stated plainly. Improvements: a sealed 100-question set ([TESTING.md](TESTING.md)), verified identity, desk instead of loss city. Future scope: [HANDOFF](HANDOFF.md#production-hardening-roadmap). What you learned. |

**A pair worth showing (version control):** ask as `ST-003` (claims executive), "Under v4, if I have the Consumables add-on and use ₹7,200 in an admissible repair, how much is payable for consumables?" Expect ₹7,200 citing `01_Policy_Wording_Private_Car_v4.pdf, clause C4A`. Repeat with "v5": expect ₹5,000 citing `15_Policy_Wording_Private_Car_v5.pdf, clause C4A`. Both were confirmed on the live URL on 19 Dec 2026 and on the local tree.

**After recording:** upload unlisted, open the link in a private window, put it in the README table, push, and verify the public repository in a private window before 9:00.
