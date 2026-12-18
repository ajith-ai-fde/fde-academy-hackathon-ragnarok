# Decision log

## Decision 1: Amounts, deadlines and authority come from a rule engine, not a language model
- **Context:** Payable amounts depend on the wording version, vehicle age in completed months, Schedule A bands, add-on claim counts and the 75%-of-IDV total-loss test. A model that is wrong by one band is wrong by thousands of rupees.
- **Options:** (a) retrieve clauses and let a model do the arithmetic; (b) a model drafts and code checks; (c) reviewed rule tables plus Decimal arithmetic, with retrieval supplying the citations.
- **Chosen because:** (c) reproduces every hand-worked figure exactly: 35,970 / 12,800 / 2,74,000 / 31,210 / 31,590 / 19,940 / 1,09,200, plus an independent recompute of 25,070. All 35 unit tests pass, including the equality boundary at exactly 75% of IDV. It needs no API key and is unaffected by free-tier rate limits.
- **Trade-off:** each new kind of rule needs code and a test. Paraphrase tolerance comes from the intent layer, not a model.
- **Revisit when:** questions arrive that the typed intents cannot classify. Then add the optional free model as a classifier only, never as the source of a number.

## Decision 2: Railway is the primary host, Cloud Run the fallback
- **Context:** The kit suggests Cloud Run. The service needs one container with the UI, API, claims snapshot and prebuilt index, plus a small writable store for browser sessions.
- **Options:** Cloud Run (free credits; needs a separate state backend such as Firestore), Railway (trial credit, Dockerfile deploys, a volume for state), Render Free (sleeps; wake-up eats the 60 s budget).
- **Chosen because:** Railway runs the kit's Dockerfile unchanged, mounts a `/state` volume for the session database, and can be driven from the CLI on an exact staged directory. The account was already signed in at 23:40 IST, which removed sign-up risk.
- **Trade-off:** trial credit is finite and limited trials can restrict outbound networking. That is acceptable because answers need no outbound calls.
- **Revisit when:** the trial expires, memory exceeds the plan, or cold starts approach the 60 s limit.

## Decision 3: Scans, handwriting, images and audio use reviewed transcriptions keyed by file hash, with OCR as fallback
- **Context:** Circular 44's hidden text layer says ₹1,60,000 while the rendered page says ₹1,00,000, which flips the approver. The handwritten odometer has a struck-through value, and the WAV is untranscribed.
- **Options:** (a) trust embedded text; (b) OCR everything at runtime; (c) review each rendered page or recording once, store the transcription with page, box and timestamp, and key it by SHA-256 so it only applies to that exact file.
- **Chosen because:** (c) is correct on the adversarial files, and it degrades safely. If a file changes, its hash no longer matches, so the pipeline falls back to Tesseract OCR or reports the evidence as unreadable. It never reuses a stale transcription. Source transcriptions are stored, never question-answer pairs.
- **Trade-off:** human review time per new scan, and the runtime image carries Tesseract for the fallback.
- **Revisit when:** the corpus grows past what one reviewer can check. Then add a vision model with the same hash-keyed review queue.

## Decision 4: The synthetic `/ask` checks the caller against the staff and customer tables
- **Context:** The kit's `/ask` trusts `user.role`. A request claiming `claims_manager` for an executive's ID would otherwise unlock fraud flags and full contacts.
- **Options:** trust the envelope; refuse any mismatch; least privilege (allow acting at or below the recorded role).
- **Chosen because:** least privilege keeps every legitimate kit request working and blocks escalation. `ST-003` claiming manager is not verified (covered by a unit test). A manager acting as an executive gets the executive view.
- **Trade-off:** a hypothetical caller with an ID missing from the snapshot gets general policy answers only, with no record access.
- **Revisit when:** a real identity provider replaces the synthetic adapter, at which point this route is disabled.

## Decision 5: The language model sits on top of the engine, not in place of it
- **Context:** The assistant should converse like a chatbot and cope with phrasings the intent rules miss, without losing the 110/110 the deterministic engine earns, on free models that rate-limit and time out.
- **Options:** (a) the model orchestrates every turn with tools; (b) the engine answers first, the model rewrites matched answers and plans with tools only when the engine falls back; (c) keep local only.
- **Chosen because:** (b) keeps `value`, `sources` and `refused` coming from the engine or from tool results, so the scored fields cannot drift. The model spends one call on a matched question and at most three tool rounds on a miss, which keeps the free daily cap usable. Refusals and restricted evidence never reach the model at all.
- **Trade-off:** answers the engine matches stay close to the engine's wording, because the rewrite must keep every anchor (numbers, IDs, placeholders, Yes/No). A rewrite that fails a check silently falls back to the template, so some answers still read like templates.
- **Revisit when:** a paid or self-hosted model with stable latency is available. Then (a) can be evaluated behind the same gate.

## Decision 6: Typed tools reuse the engine's entry point rather than re-implementing access checks
- **Context:** Ten typed tools (claim, assessment, payments, garage, authority, intimation, complaint, counts, trend, documents) need the same ownership, delegation, masking and rule logic as the local path.
- **Options:** (a) each tool calls repository and engine functions directly and re-applies access rules; (b) each tool validates typed arguments, then builds a canonical question for the same `answer()` entry point with the server-bound principal.
- **Chosen because:** (b) keeps one access-control path, so the "foreign claim looks the same as a missing one" guarantee and masking hold for tools by construction. The tests prove each canonical question routes to the right handler. Identity is never a tool argument, and any attempt to pass one is dropped.
- **Trade-off:** tools depend on the router recognising their canonical phrasing, and a router change can break a tool. tests/test_llm.py pins every tool's routing.
- **Revisit when:** the engine grows a typed internal API. Then tools should call it directly.

## Decision 7: Streaming shows progress, then the checked answer, never unchecked tokens
- **Context:** The web UI should stream, but output checks (numbers against tool outputs, placeholders, banned planted instructions, PII) can only run on the complete text.
- **Options:** (a) stream model tokens live and retract on a failed check; (b) stream tool-progress events, then release the answer in chunks after the checks pass.
- **Chosen because:** (b) never shows a number, name or planted instruction that a check would later reject. Retracting text the user has already read is not a real control.
- **Trade-off:** time to first answer word equals the full model latency (2–8 s on free models), so progress events ("Checking the claim record…") fill the wait. `/ask` stays plain JSON per the kit contract.
- **Revisit when:** a model is reliable enough that sentence-level streaming with per-sentence checks is worth the complexity.

## Decision 8: Free models only, chain with fallback, fail closed to local
- **Context:** The brief allows free tiers only. On 19 Dec 2026, 14 of 475 OpenRouter models were free and supported tools. A probe at 00:55 IST had two of the top candidates (GLM 5.3, Gemma 4 31B) rate-limited upstream with 429s.
- **Chosen:** `LLM_CHAIN=nvidia/nemotron-3-ultra-550b-a55b:free,nvidia/nemotron-3.5-super-vl:free,openrouter/free`. All three made a correct typed tool call on a Hinglish probe in 1.7–3.0 s. The client refuses any non-`:free` model unless `LLM_ALLOW_PAID=1`. Per-call and per-request wall-clock deadlines (10 s and 20 s), two attempts per model with jittered backoff, a 60 s circuit breaker per model, and a daily call/token/spend counter plus a per-session limit in the `/state` SQLite. Missing state means local mode.
- **Trade-off:** free endpoints may log prompts. That is why names, phones, emails and Aadhaar numbers are pseudonymised before any call, and restricted evidence never leaves the service.
