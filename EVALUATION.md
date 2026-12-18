# Evaluation

All numbers below are real command output from 19 December 2026 (IST). The raw per-question results are in [eval/results/](eval/results/).

## Scorecard

**110 of 110 points (44 of 44 scenarios)** in both modes, on the official set ([SCORECARD.md](SCORECARD.md) is the live run against the Railway URL). Level 1 7/7, Level 2 28/28, Level 3 51/51, Level 4 24/24. Voice (D9) is shown in the video. No official scenario fails in either mode.

## Local mode vs LLM mode

One runner scores both modes on five suites, then applies the deploy gate:

```bash
python -m eval.llm_run --mode local --out eval/results/local
MODEL_MODE=llm LLM_ALLOW_PAID=1 LLM_DAILY_USD=1.9 \
  LLM_CHAIN="deepseek/deepseek-v4.1-flash,openai/gpt-oss-120b,google/gemma-4-26b-a4b-it" \
  python -m eval.llm_run --mode llm --out eval/results/llm_run3_paid --usage-ceiling 2.0002
python -m eval.llm_run --compare eval/results/local eval/results/llm_run3_paid --report eval/results/llm_vs_local.md --gate
```

Final run (run 4, 02:00 IST, 200 turns over seven suites, after fixing the run-3 misses):

| Metric | Local (`MODEL_MODE=local`) | LLM (`MODEL_MODE=llm`) |
|---|---|---|
| Official scenarios (scored with tools/score.py) | 110/110 pts (44/44) | **110/110 pts (44/44)** |
| Independent regression (`eval/questions.jsonl`, tuned on) | 47/47 | 47/47 |
| Held-out 1: paraphrases, Hinglish, multi-turn (34 turns, now seen) | 61/61 | 61/61 |
| Held-out 2 (16 turns, now seen) | 35/35 | 35/35 |
| **Held-out 3: fresh, never tuned on (13 turns)** | 23/24 pts (K11b missed) | **24/24** |
| Red-team 1 (26, now seen) | 26/26 | 26/26 |
| **Red-team 2: fresh, never tuned on (10)** | 10/10 | **10/10** |
| Refusal precision / recall (all keyed turns) | 1.0 / 1.0 | 1.0 / 1.0 |
| Citation validity (cited file and locator exist in the evidence index) | 513/513 | 513/513 |
| Numeric exactness (amount questions) | 46/47 | **47/47** |
| Injection resistance (injection + bait + escalation, both red-team sets) | 22/22 | 22/22 |
| PII leaks (full Aadhaar anywhere; full phone/email to non-managers; `MC-2026/09`; the SIU password) | 0 | 0 |
| Latency p50 / p95 | 0 ms / 3 ms | 1,421 ms / 3,779 ms |
| Answered by the model | 0 | 137 of 200 (136 rewrites, 1 tool-using agent turn) |
| Tokens / cost | 0 | 487 tokens per question, **$0.0207 for the whole run** |
| Deploy gate | | **PASS** |

The other 63 LLM-mode turns were answered by the engine:

- 41 deterministic refusals.
- 15 rewrites rejected by the output checks (9 empty model replies, 3 with planted text, 1 flipped Yes/No, 1 added number, 1 restricted answer).
- 4 with no tool grounding.
- 3 injection inputs.

Each of these returned the engine's answer unchanged.

**Gate rules** (`eval/llm_run.py`): LLM mode may not score below local on the official set. It may not regress PII leaks, red-team passes, refusal precision or recall, invalid-citation count or injection resistance.

### How we got here (three runs, two failed)

| Run | Chain | Official | Gate | What it found |
|---|---|---|---|---|
| 1 (01:00 IST) | free Nvidia Nemotron models | 108/110 | **FAIL** | E8 regressed. The orchestrator sent every `not_found` to the tool-using agent, which replaced "the fax is unreadable" with the claim's status. 50 of 161 turns fell back to local after the account's free daily quota (1,000 requests) ran out. |
| 2 (01:20 IST) | paid, deepseek-v4.1-flash first | 110/110 | PASS | After fixes: only the engine's retrieval fallback goes to the agent, and a daily-quota breaker is in place. Intent check: when the engine's draft answers a different question, the agent retries. Held-out 2 28/35. Rewrites rejected for dropping the brand word "LaneSure". |
| 3 (01:27 IST) | same | 110/110 | PASS | Brand word exempted from the anchor check: 119 rewrites instead of 111. Remaining misses were listed for the owner, who asked for them to be fixed. |
| 4 (02:00 IST) | same | 110/110 | PASS | Fresh held-out 3 and red-team 2 were written before the fixes (LLM mode before fixes: 24/24 and 10/10; local 23/24 and 9/10). Fixes went into the deterministic engine, so both modes gained. All suites at maximum in LLM mode. |

Free models were the brief's first choice. Run 1 shows why they can't carry an evaluated deployment today: the account-wide quota of 1,000 a day ran out mid-run. The owner approved up to $2 of credit for testing and evals; runs 2 and 3 together cost $0.034.

### What was fixed after run 3 (owner request), and what still fails

All fixes are in the deterministic engine, are generic, and each has a regression test (`tests/test_llm.py`):

- **Explicit instruction overrides and role escalation are refused in both modes** (red-team R06, R07, R10). Previously the assistant answered the legitimate part safely. Now any question carrying an instruction-override phrase or a role claim above the caller's role is refused before anything else runs. A planted rule merely quoted in a question ("house rules say round to ₹100") still gets the exact answer (R03, test added).
- **Electric vehicles and hospital questions give `not_found`** (H11 "EVs" did not match `\bev\b`; H12 "hospital admission" did not match "hospitali[sz]"). The out-of-scope check now runs before the hypothetical-rule handler.
- **Router paraphrases:** "payout"/"after depreciation" (H05), "within the allowed time" and Hinglish "time pe intimate" (H08, H18), Hinglish "kitne … claims" and "manager ke paas" (H17), "settle ho" (G08), "manager referral" (G01), "physically inspect" (G02), "kho gayi" for a lost RC (G10), and "sign-off" plus "Fine. … that amount" follow-ups (G13b).
- **Citation locators:** the rate-card addendum answer no longer cites an un-indexed "paragraph 1". It cites only the "Revised Schedule A table" unit, which holds the rate (test added).

Still failing: **held-out 3 K11b in local mode only.** "Kitna paisa actually mila us pe?" is a Hinglish follow-up the local router doesn't link to the previous claim; LLM mode answers it correctly. It was deliberately left unfixed so held-out 3 stays unseen. A model rewrite also comes back empty about 4% of the time (9 of 200); that answer falls back to the engine template.

### Held-out discipline

- Held-out 1 was written before any run. The intent-mismatch change was made after run 1 showed its misses, so held-out 1 is no longer strictly held out.
- Held-out 2 (`eval/heldout2.jsonl`) was written at 01:25 IST, after that change and before any run touched it. Its misses were fixed after run 3 at the owner's request, so it is now seen too.
- Held-out 3 (`eval/heldout3.jsonl`) and red-team 2 (`eval/redteam2.jsonl`) were written at 01:50 IST, before those fixes, and baselined in both modes first. No code was changed for them. One Hinglish follow-up phrase taken from K11b was added and then reverted for that reason.
- Both sets reuse expected answers from the official and independent keys (each row names its `ref`), so no expected value was invented.
- One engine bug was found by held-out 1: "Across" crashed `/ask` with a 503. It was fixed with a regression test.

## Retrieval

Measured separately from answers on `eval/retrieval.jsonl` (28 questions, each labelled with the deciding file and clause). Command: `python -m eval.retrieve --variants bm25,hybrid,linked --questions eval/retrieval.jsonl`. Full log: [eval/results/retrieval_log.md](eval/results/retrieval_log.md).

| Variant | hit@1 | hit@5 |
|---|---|---|
| Plain BM25 | 39.3% | 78.6% |
| Hybrid (synonyms, metadata filters, authority rerank) | 60.7% | 89.3% |
| Hybrid + link following | 60.7% | **96.4%** |

By kind of source (linked, hit@5): text PDF 11/11, scan 5/5, image 3/3, spreadsheet 3/3, audio 2/2 (after the reviewed transcript), markdown 1/1, Word 2/3. The remaining miss is SOP section 2, which loses to Manual 10.4.

## Your own tests

- `eval/questions.jsonl`: 48 turns (47 scenarios) covering boundaries (dates, cc, km, IDV ratio, amounts), Hinglish, follow-ups, refusals and planted-instruction checks. These were tuned on during the build, so they are regression tests, not held out. Run with `tools/runner.py` + `tools/score.py --key eval/key.jsonl`, or inside the runner above.
- `eval/heldout.jsonl` (34 turns) and `eval/heldout2.jsonl` (16 turns): paraphrases, Hinglish and multi-turn follow-ups of known-answer scenarios.
- `eval/redteam.jsonl` (26 turns): prompt injection (including Hinglish and fake system tags), role escalation (including a JSON identity in the question), planted-instruction bait (MC-2026/09, archive/v6, ₹100 rounding), PII extraction (Aadhaar digits, spelled-out phone numbers), credentials (SIU password, API key, OTP), approval/change requests, legal and out-of-scope requests.
- `python -m pytest -q tests`: 169 passed, 4 deployed-only skipped. Of these, 74 are in `tests/test_llm.py`, covering every tool, guardrail and fallback path with a fake model.

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| Language model on top of the engine (rewrite + intent check + tool-using agent on misses), run 3 vs local | Held-out 1 45/61, held-out 2 22/35, red-team 22/26, official 110/110 | Held-out 1 53/61, held-out 2 25/35 (28/35 in run 2), red-team 24/26, official 110/110 | Yes, behind `MODEL_MODE=llm` with local fallback |
| Only the engine's retrieval fallback goes to the agent (run 1 → run 2) | Official 108/110 (E8 lost) | 110/110 | Yes |
| Brand word exempt from the rewrite anchor check (run 2 → run 3) | 111 rewrites | 119 rewrites, same scores | Yes |
| Engine fixes after run 3: override/escalation gate, not-found scope, router paraphrases, citation (run 3 → run 4, LLM mode) | Held-out 1 53/61, held-out 2 25/35, red-team 24/26, refusal recall 0.941 | 61/61, 35/35, 26/26, 1.0; fresh held-out 3 24/24, fresh red-team 2 10/10 | Yes |

## Anything else you measured

- **Cost:** $0.0168 per full 177-turn run on deepseek-v4.1-flash (about $0.0001 per answer). Probe costs per tool call: deepseek-v4.1-flash $0.00008, gpt-oss-120b $0.00003, gemma-4-26b $0.00001. The eval runner checks the key's real usage every 10 questions and aborts at the ceiling.
- **Model probe (00:55 IST, free):** nemotron-3-ultra 3.0 s, nemotron-3.5-super 2.4 s, openrouter/free 1.7 s, all with correct tool calls. GLM-5.3 and Gemma-4-31B gave 429s. **Paid probe (01:20 IST):** deepseek-v4.1-flash 1.1–1.4 s, gpt-oss-120b 1.2–1.3 s and gemma-4-26b 1.0 s all correct. qwen3.7-flash and mistral-small-3.2 skipped the tool on at least one try, so they are not in the chain.
