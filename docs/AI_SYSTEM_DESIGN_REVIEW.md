# Does LaneSure solve the claims desk problem?

**Decision memo · 19 December 2026 · Synthetic data only · Repository base `595f3e8` plus local changes**

**Keep the architecture for the hackathon. Hold real customer use.** The strongest part is the division of responsibility. Code checks permissions, selects policy rules, reads records and calculates rupees. A language model can help with unfamiliar wording and presentation. The biggest demonstrated weakness was getting the deciding evidence into the final reply. The next investment should be independent review of unfamiliar requests, especially those where two plausible rules compete.

A claims executive asking about a ₹7,200 consumables bill illustrates the problem. The same bill under the Consumables add-on is paid in full under wording v4 and capped at ₹5,000 under v5. Both answers need clause C4A, in different files. The [paired questions V01 and V02](../eval/fit_validation.jsonl) returned both amounts and the corresponding sources correctly. A fluent answer with the wrong version would fail the desk.

## What counts as a match

I used the [organiser brief](../hackathon/START_HERE.md), [API contract](../hackathon/API.md), [data guide](../hackathon/DATA.md), [product requirements](../PRD.md) and [business requirements](BRD.md) as the acceptance criteria. The business date is 18 December 2026. LaneSure is fictional. Public literature informs the engineering assessment. Only LaneSure's issued documents and records decide its insurance answers.

The [System Design Handbook guide](https://www.systemdesignhandbook.com/guides/ai-system-design/) covers problem definition, data preparation, inference, freshness, privacy, performance, reliability and feedback. For this application, the most important lifecycle is the release of a reviewed policy rule and its evidence. There is no custom model training job. A new circular can change the right answer while every model weight stays fixed.

| Desk requirement | Evidence and decision | Remaining condition |
|---|---|---|
| Give the right amount or status, explain how it was derived | **Strong fit.** [Assessment](../app/assessment.py) uses Decimal, [rules](../app/rules.py) select wording and [repository](../app/repository.py) reads the database. Local checks passed all 53 amount expectations under their configured tolerances. | Validate amounts and reasons against independently adjudicated records, including uncertain evidence and disputed dates. |
| Reconcile changing rules and difficult files | **Good fit for the supplied snapshot.** [Ingestion](../app/ingest/manifest.py) recorded 107 files and 788 units. 96 files were accepted, 7 quarantined, 2 restricted and 2 unreadable. All 32 verification checks passed. | Reviewed transcripts depend on file hashes. A new scan, audio file or reissued rule needs review. The fingerprint identifies inputs. A reviewer still needs to check the encoded rules. |
| Cite the clause that decides the answer | **Improved locally.** Direct hit@5 rose from 25/28 to 27/28. Replies with every labelled source rose from 15/28 to 28/28. | The 28 questions are development data. One direct miss remains. Independent reviewers must check the meaning and completeness of the answer. |
| Respect roles and decline prohibited actions | **Meets tested synthetic cases.** Both local red-team sets passed, 36/36. No leaks were detected by the configured checks. [Access checks](../app/access.py) precede disclosure. The model has no write tool. | The kit trusts the supplied identity. A valid ID and role do not prove who sent the request. This blocks real records. |
| Work in conversation and by voice | **Partial evidence.** Existing English, Hinglish and follow-up suites passed locally. [Browser sessions](../app/session.py) separate the principal from question text. | The [D9 voice scenario](../hackathon/SCENARIOS.md) requires a spoken exchange on video. The README still has a pending walkthrough. No real microphone, speaker or accessibility test was performed here. |
| Respond within 60 seconds and achieve warm p95 at or below 5 seconds | **Local target met.** The official in-process API replay had a 5.9 ms p95. The archived model run had a 1,585 ms p95. | Public cold start, connection overhead, sustained concurrency and a provider outage on the changed revision remain unmeasured. |
| Operate within the event's free allowance | **Open.** The README describes paid model IDs with a daily cap. The [event rules](../hackathon/START_HERE.md) allow free tiers and free credits only. | Verify the source of credits for hosting and inference. A spend limit or internal approval cannot establish eligibility. Local mode avoids model charges. |

## What the experiments showed

### 1. A high retrieval score hid a delivery problem

The original linked metric counted a result found after walking references beyond five ranked units. That is useful evidence coverage, but it overstates performance under a five-result budget. The old 96.4% and the new 96.4% measure different things. The [updated evaluator](../eval/retrieve.py) reports each separately, checks the returned file and locator, and checks additional required sources. Seven broad labels were made precise, including an exact chat message and audio timestamps. The original question texts and official keys were preserved.

| Measurement on the same 28 questions | Earlier local behaviour | Current local behaviour |
|---|---:|---:|
| Deciding unit ranked first | 17/28 (60.7%) | 20/28 (71.4%) |
| Deciding unit in the first five | 25/28 (89.3%) | 27/28 (96.4%) |
| Found with additional references | 27/28 (96.4%) | 28/28 (100%) |
| Final response cited the primary source | 16/28 (57.1%) | 28/28 (100%) |
| Final response cited all labelled sources | 15/28 (53.6%) | 28/28 (100%) |

Plain BM25 found 22/28 in the first five. The remaining direct miss, R07, asks about a recovery truck in Nashik. The deciding endorsement E-07 is reached by following the manual. The towing handler cites it directly. Document search, a domain calculation and a final answer are separate paths. These counts can legitimately differ.

The [Microsoft RAG evaluation guidance](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/rag-evaluators) separates retrieval from groundedness and completeness. [Gao et al., ALCE](https://aclanthology.org/2023.emnlp-main.398/) likewise evaluate citation quality separately from answer correctness. Here the historical citation validator accepted database strings and some partial locators. The new check is stricter, but spreadsheet labels still resolve at row granularity. Neither check proves every statement follows from the source.

### 2. New questions exposed failures the official score missed

I wrote the expected results from the corpus before running each batch. Both batches use an executive identity. They are small, English-only, author-written samples. They do not measure customer experience or population accuracy.

| Batch | First run | After fixes | Interpretation |
|---|---|---|---|
| [12 probes](../eval/fit_probe.jsonl), following the initial changes | Top five 11/12, primary citation 9/12 | 12/12 on each | P03, P05 and P07 initially cited the correct clause but omitted the decisive sentence. Tests now check the returned text as well. |
| [10 validation questions](../eval/fit_validation.jsonl), written after the probe fixes | Top five 10/10, primary citation 8/10 | 10/10 on each | V05 found the survey date rule at rank two but abstained. V08 found Engine Protect P2 at rank one but answered from the standard deductible schedule. |

**The first-run 8/10 is the most useful warning.** Improving search alone would have changed neither failure. All three sets have now been used for development. The [measurement file](../eval/results/fit_audit.json) preserves first runs, ranks, miss IDs and subsequent checks. The result after tuning measures regression coverage.

### 3. The model's incremental value remains uncertain

The nine saved [run 7 files](../eval/results/llm_run7_paid/) contain 216 turns. Of these, 164 final answers came from narration, 52 came from local paths and **zero** final answers were tagged as tool-agent completions. That does not rule out tool attempts. Earlier runs in [EVALUATION.md](../EVALUATION.md) show that a model helped with some paraphrases before engine improvements. The final suites reached the same scores locally. They cannot tell us whether today's users resolve a case faster with rewrites.

The recorded run total was about $0.0136 in reported response metadata. Failed attempts and intermediate calls may be absent from that figure. Use actual provider accounting for a budget decision. The archived run passed the revised comparison checks against the current local results. The modified code still needs a fresh test in model mode.

[Anthropic's workflow guidance](https://www.anthropic.com/research/building-effective-agents) supports adding autonomy when a measured gain justifies the cost and latency. Keep the engine authoritative and the language layer optional. Compare local answers, narration and tool-assisted recovery on the same unseen questions. Log successful recoveries, unnecessary rewrites, incorrect overrides, latency and cost per correctly resolved case.

## What changed in the workspace

| Observed failure | Change and evidence |
|---|---|
| A same-length document edit could reuse an obsolete index. Parser revision, reviewed text and the scenario date could change independently. | [Manifest](../app/ingest/manifest.py) and [startup validation](../app/retrieval.py) now compare content fingerprints covering those inputs and the claims database. The in-memory index still requires a restart or forced reload. |
| “Toward” triggered towing advice. A question about when a complaint was raised returned the later resolution deadline. A garage return date produced today's status. | [Routing](../app/answer.py) now separates these intents. The recorded complaint was raised on 9 December and is due for resolution on 23 December. The corrected garage date is 15 June. |
| A January 2027 nylon question got 40% instead of 35%. The calculation path referenced an empty revised-rate dictionary. | [Rules](../app/rules.py) and [assessment](../app/assessment.py) use the same reviewed revised table. A missing table stops the affected calculation. The API reports that it cannot verify the rate. |
| The first three sentences sometimes contained only headings and part of the rule. A regional exception could eclipse general authority. | Short clauses are kept intact. The local fallback filters regional evidence and drops unrelated neighbouring citations. It asks for a narrower question on long sections. Staff recording lookups return the verified claim reference without quoting the caller's details. |
| A comparison could skip missing suites or accept a model run answered entirely by local fallback. | [Comparison checks](../eval/llm_run.py) now catch incomplete runs, missing model participation, detected leaks, numeric or injection failures, latency overruns and suite regressions. [Regression tests](../tests/test_fit.py) cover the main failure modes. |

### Verification boundaries

*Update, 19 December 2026, 07:3x IST (after this memo was written): the changes were committed as `7065b79`, deployed to Railway as `486115b9` with `MODEL_MODE=local`, and scored live: official 110/110 (median 522 ms), extra 47/47, deployed tests 4/4. The fingerprint reported by `/readyz` equals the staged build. The first and fourth bullets below describe the position before that deployment. Voice, the video, model-mode behaviour on the changed code and credit eligibility remain open; the live service avoids the eligibility question by running the engine alone.*

* A fresh local replay scored 44/44 scenarios for 110/110 automated points. The 216-turn replay passed every existing suite. The latest test run had 196 passes, 4 deployed-only skips and 2 FastAPI lifecycle warnings.
* A local FastAPI TestClient replay covered 53 official requests. An eight-worker check repeated the 12 probes ten times. All 120 responses were stable, with p95 of 32.5 ms and a maximum of 36.7 ms. This was a short in-process check during the review, excluding the network and external model.
* The historical [live scorecard](../SCORECARD.md) was left intact. No deployment, provider call, new live scorecard or video was made. The current local results do not replace those deliverables. See [reproduction commands](../EVALUATION.md#local-review-on-19-december-2026).

## What to build next

### Before submission

1. **Owner and presenter** — Check credit eligibility. Use local mode if funding is unclear. Choose one tested revision, run the live scorer against that exact revision and retain its evidence fingerprint. The earlier public score belongs to the earlier deployment.
2. **Presenter** — Complete the [8–10 minute walkthrough](../hackathon/VIDEO.md). Demonstrate voice input, spoken output and the displayed deciding clause. Show the v4/v5 pair and a refusal. Insert the recording link and verify access. Without that evidence, the four voice points remain unverified.
3. **Engineer** — Keep the direct and expanded metrics separate in the presentation. Explain R07 and V08. A known miss plus a measured correction is more informative than an undifferentiated perfect score.

### Before a supervised pilot

| Priority and owner | Action | Proposed decision test |
|---|---|---|
| P0 · Identity and security | Keep the demonstration isolated. For real records set `SYNTHETIC_DEMO=0`, remove public kit access, bind identity to a verified server-side principal and recheck ownership and delegation for each tool and displayed excerpt. | Spoofed, expired, cross-account and out-of-scope delegate attempts disclose nothing. No tool can modify the claims store. |
| P0 · Data and privacy | Inventory what leaves the service. [Vault](../app/llm/pii.py) masks known names and selected patterns. The [orchestrator](../app/llm/orchestrator.py) can still send claim references, user text and case facts. Review provider routing, retention, consent and recording handling. | Keep real data local until an approved data-flow review and synthetic outbound-payload tests pass. |
| P0 · Claims operations | Replace loss city as a proxy for the handling desk in [regional decisions](../app/events.py). A desk transfer can change the applicable authority. Distinguish incomplete timestamps from an actual late report. | Test identical losses handled by different desks, exact cutoff times and missing timestamps. Ask for missing facts or refer uncertain cases to staff. |
| P1 · Knowledge owner | Version the documents, tables, prompts, model chain and tests together. Require source-owner review before promoting a changed rule. Run verification on the staged artefact and rehearse rollback. | A changed clause either updates the answer and provenance together or blocks that decision until reviewed. |
| P1 · Evaluation lead | Freeze 100 new questions before running them. Include different claim IDs, English and Hinglish, contradictory evidence, multiple roles, novel phrasing and unanswerable cases. Have a second reviewer settle disagreements. | Apply the PRD's ≥90% direct hit@5 on answerable evidence questions, zero observed disclosure, warm p95 ≤5 s and every request under 60 s. Also report value accuracy, citation support, clarification quality and missed refusals by group. |
| P1 · Platform | Use the [existing event logs](../app/obs.py) to track p95/p99, errors, traffic, queue saturation, retrieval misses, provider fallback and spending by release. Test cold starts, provider failures, state loss and rollback. | Verify that an outage preserves refusals, source integrity and correct amounts. Scale beyond the single instance only after testing shared state, budgets and deduplication. |

For privacy controls, [OWASP's prompt injection guidance](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) recommends least privilege and treating external content as untrusted. [OpenRouter's data collection policy](https://openrouter.ai/docs/guides/privacy/data-collection) describes retention and provider-dependent handling. For rollout, [Google SRE](https://sre.google/sre-book/monitoring-distributed-systems/) explains the operational signals, and the [NIST Generative AI Profile](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence) provides a voluntary framework for assigning and reviewing risk. None of these establishes legal compliance for an insurer.

### Prove business value before expansion

Run a supervised crossover exercise on synthetic cases. Give each executive comparable, different cases with and without the assistant, reversing the order for half the participants. Have a reviewer who cannot see which workflow was used check the amount, eligibility, clause, explanation and next action. Measure median time to a **correct, supported resolution**, rework, escalation quality and severe errors. A fast incorrect answer counts as a failure. The repo has no baseline for human handling time, so no productivity or savings claim is justified yet.

Use review findings to grow a separate regression suite while keeping a fresh evaluation sample sealed, consistent with [continuous evaluation guidance](https://developers.openai.com/api/docs/guides/evaluation-best-practices). Try dense retrieval or a reranker only where the deciding evidence is repeatedly absent from the candidate set. Compare the same eligible documents, rank budget, response quality and cost. [BEIR](https://arxiv.org/abs/2104.08663) establishes BM25 as a credible baseline and [contextual retrieval research](https://www.anthropic.com/research/contextual-retrieval) suggests ways to improve isolated chunks. Neither benchmark predicts LaneSure's results. For this corpus, the evidence favours improving rule selection and answer verification first.
