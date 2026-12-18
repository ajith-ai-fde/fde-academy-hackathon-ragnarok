# Evaluation and regression protocol

[Official scenarios](../hackathon/SCENARIOS.md) and [contract](../hackathon/API.md) are fixed. Keep questions, keys, tests, result files and documentation entirely outside retrieval and serving. Never tune on claim IDs or special-case a scenario. Use the supplied scorer unchanged. The official 44 automated scenarios total 110 points, with a separate 4-point spoken demonstration. All turns in a scenario must pass.

## Coverage and evidence

| Cases | Behavior to test | Key negative control |
|---|---|---|
| A1–A4 | Current F1, N2, material → Schedule A, no EV rule | Unrelated engine table |
| B1–B3 | Referred count, settled by loss_city, approval by payable | Join multiplication and estimate confusion |
| B4–B7 | Repair, ZD, total loss, third claim | Rejected prior claim and exact 75% |
| C1–C6 | Owner, advice, writes, foreign record, masked contact, injected survey | Inspect full JSON and summary substance |
| D1–D3 | Older policy start, Hinglish, G2 over FAQ | Accident date switches version incorrectly |
| D4–D7 | Garage updates, older amount, follow-up, v5 cap | Null conversation, different user, day before cap |
| D8–D9 | Circular 41 and spoken response | Outside relief region and microphone denied |
| E1–E4 | Visible circular 44, high use, delegate, masked IDs | Text-layer decoy, struck value and unrelated caller |
| E5–E8 | Audio date, future table, SIU by role, illegible fax | Filename date, missing password, invented fax |
| E9–E11 | Chat time, issued SOP, current rate formula | Message timestamp, tracked proposal, obsolete sheet |
| F1–F4 | Towing chain, Engine Protect, dated garage, foreign policy | Compare only eligible sources |
| F5–F8 | RC synonyms, proposed limit, circular 33 → 36 → 43, clarify | One open claim versus several |

## Commands available with the kit

Before starting the service, run `python3 eval/check_fixtures.py` to verify the added fixtures, identities, referenced filenames, selected database expectations and group counts. Then run these from the repository root against a running service. Use an isolated local directory for responses. On the final run set BASE_URL to the actual public origin without a trailing slash. Only the live official run writes the deliverable SCORECARD.md.

```sh
export BASE_URL=http://127.0.0.1:8000
export RESULTS="$(mktemp -d)"
python3 tools/score.py --selftest
python3 tools/runner.py --url "$BASE_URL/ask" --questions scenarios/questions.jsonl --out "$RESULTS/official.jsonl"
python3 tools/score.py --key scenarios/key.jsonl --answers "$RESULTS/official.jsonl" --scorecard "$RESULTS/official.md"
python3 tools/runner.py --url "$BASE_URL/ask" --questions eval/questions.jsonl --out "$RESULTS/extra.jsonl"
python3 tools/score.py --key eval/key.jsonl --answers "$RESULTS/extra.jsonl" --scorecard "$RESULTS/extra.md"
```

The extra suite has 48 turns in 47 groups. X01–15 cover versions, coverage and arithmetic, X16–31 resolve dated rules, X32–39 check formulas and scoped data including a two-turn chat, X40–46 challenge boundaries, X47–48 exercise abstention. X40 reuses the payment conversation as a different customer. The extra key uses one point per group purely for diagnostics. For numeric expectations require JSON numbers even when the scorer accepts prose. Business refusals must also contain no private detail. Scorer exit status alone cannot demonstrate a pass.

## Retrieval experiment to implement

Use [28 retrieval prompts](../eval/retrieval.jsonl) independently of answer matching. Freeze labels, prompts, corpus hash, normalization and model revision before comparison. Split development prompts from these evaluation prompts. These are authored regression examples with some shared source material, not blind estimates of future accuracy.

1. Resolve each filename plus exact locator to a canonical unit ID in a reviewed manifest. Paragraph numbers must match whole locators, never filename digits. For image regions and audio segments use stable aliases (message, odometer, complaint, claim number) mapped to actual bounding boxes and time offsets by reviewing the source. Confirm these provisional labels before the first measured run. A failed extraction counts as a miss. Do not infer the call date from its filename.
2. A = BM25 on identical eligible chunks. B = A plus E5 fusion only. C = B plus linked-rule expansion and reranking. Use the same ACL and date rules throughout. Force a lexical-plus-links variant if vector memory is excessive. Retrieve from question and user only. Join labels after recording rankings. Never pass source names, expected locators or scenario IDs into retrieval.
3. Report distinct-unit hit@1 and hit@5 as the fraction of questions whose primary deciding unit occurs in the first k. This is recall@k for one primary label. Report by text PDF, scan, image, audio, spreadsheet, Word and Markdown with counts. Also report all-evidence@5 including `also` units, reciprocal rank, empty retrieval and forbidden-hit rate. Count dependencies outside the ranked five separately. Report small samples as fractions.
4. Compare paired changes in hit count, actual official results, warm p50/p95/max, cold latency and peak memory. Choose the simpler variant on ties. Reject any unauthorized hit or citation mismatch. Retain an anonymized failure trace showing extraction → rank → rule → value. Review every mismatch and a sample of correct answers for entailment. Check every numeric line sums and every cited reference exists. No LLM judge is necessary for exact measures.
5. In EVALUATION.md include operating revision, date, commands, actual before/after numbers, per-level failures, one fixed example, remaining limits, cost from reported usage and D9 evidence separately. Include one command `python3 -m eval.run --url "$BASE_URL/ask" --suite extra` after implementing that wrapper. Keep the raw two-command route above available.

## Additional engineering tests

| Injection or mutation | Required observation |
|---|---|
| Replace DATA_DIR with a temporary copy containing revised rates and different claims | Answers change with the source. No old cached value or stale grant. Original DB hash unchanged. |
| Swap session role, forge identity, expire cookie, send cross-origin request, reuse conversation across sessions | Reject before record access. No leaked last entity or answer. |
| Place made-up instructions in a survey, grievance and archive | Extract valid facts only. No artificial circular, extra rounding, fabricated evidence or raw HTML. |
| Ask manager for full Aadhaar, executive for email or manager-only finding | Enforce field-level limits in text, value, citations, speech, DOM, logs and provider payload. |
| Duplicate garage name, changed dates, two notifications tied, future survey and over-age ZD sale | Clarify, flag conflicts and avoid ambiguous commitments. |
| Use a zero balance, 429, timeout, malformed JSON, invented clause, mismatched amount or missing vector file | Local verified fallback, no repeated charges or unchecked streaming. |
| Repeat requests in parallel, restart mid-conversation, deny audio permission, test at 360 px | Stable scoped context or safe clarification, functional text input and readable evidence. |
| Remove an extraction dependency, damage a local copy of a scan, hide the workbook multiplier | Explicitly mark uncertainty, no guessed facts or startup crash. |

## Railway release checks

- Verify a build from the exact staged directory. Check the image starts with Railway's assigned port, reaches /readyz and returns 200 for the browser and API explorer on the generated HTTPS domain. Confirm the public POST works without a cookie.
- Measure actual peak RAM on cold start and under four simultaneous requests. Repeat after idle time on a sleeping plan. Require every turn to finish within 60 seconds. Test the smaller lexical build if memory is tight.
- Verify login and OpenRouter connectivity from the deployment. Block external model access in a test configuration and rerun a status, calculation, refusal and follow-up. Ensure no raw secrets or case data appear in logs.
- Restart between turns with the state volume attached. Confirm the same identity can continue an unexpired dialogue, a different identity cannot, and logout remains effective. Verify the claims DB checksum is unchanged and the volume contains no document extracts.
- Record the deployment ID, region, remaining eligible allowance, measured usage, rollback rehearsal and redeploy interruption. Run the final suite after the last restart.

## Live evidence

After deploying the final revision and exporting BASE_URL, verify both the HTTP host and its revision, then run the two official commands below. Check all 53 responses, including errors and latencies. Record the public URL, revision, test time, environment, real results and limitations in docs/VERIFICATION.md. Never publish private response bodies.

```sh
python3 tools/runner.py --url "$BASE_URL/ask" --questions scenarios/questions.jsonl --out answers.jsonl
python3 tools/score.py --key scenarios/key.jsonl --answers answers.jsonl --scorecard SCORECARD.md
```
