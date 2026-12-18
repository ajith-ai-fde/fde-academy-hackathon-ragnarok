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
