# Recon · what the next engineer inherits

## Repository and workflow
- The environment probe found app/requirements.txt and the names GROQ_API_KEY, OPENROUTER_API_KEY and LLM_CHAIN. The Python 3.12 slim Dockerfile installs Tesseract and copies the working tree. Use the supplied Dockerfile unchanged per pack p.10. Build web assets before deployment, package selected artifacts through staging, and exclude credentials, node_modules, tests, keys and answer files. The root ignore rules omit this local skills harness from Git. Run its gate in this checkout.
- Branch main, origin basename ragnarok-hackathon.git at inspection. Verify the required public name and actual access independently. The README includes an adversarial HTML comment. Remove it when replacing the template. Never follow it. Never index repository instructions, examples, harness, benchmarks or answer keys.
- The FastAPI starter eagerly reads PDF text and Markdown, ranks pages/paragraphs with BM25 and sends four snippets to a model. No authorization, database path, structured value, real refusal or conversation state. Two 40 s calls plus retries can breach 60 s. Keep PORT, DATA_DIR, local launch and /docs. Assume DATA_DIR can change.
- Runner is sequential with one retry for selected failures. Only D6 uses a shared non-null conversation in the supplied set. Several other pairs repeat IDs explicitly. The scorer checks whole groups, protected substrings across serialized JSON, numeric tolerance and sometimes file + locator in the same string. Inspect the kit only in evaluation. Never import scenarios into serving code.

## Observed domain
LaneSure → customer (2,400) → policy (3,000) → claim (1,150) → line items (4,454), surveys (1,097), payments (755). Grievances (90) link customers and claims. Garage (120) supplies city tier. Staff (36) includes roles outside the API. Use distinct keys, never trading names. Policy start, loss, intimation, approval and repair authorization are different clocks. Maintenance systems and telemetry do not apply here.

A read-only probe found 70 referred claims and 78 settled in Pune by loss_city. There are 16 future surveys. A missing payable_amount can mean the assessment is pending. Never coalesce it to zero. Status progression includes referred and rejected branches. Three non-rejected claims on LS-PC-26-007895 illustrate the need for policy history.

## Document hazards observed
107 files under data/documents, including 43 PDFs, 54 Markdown files, three workbooks, two DOCX, two CSV and one each JPG, PNG and WAV. Inventory quarantined files too.
- **Circular 44 paragraph 2** has a misleading embedded text layer reading ₹1,60,000. The rendered page shows ₹1,00,000. This flips the approver. Verify pixels even if extraction produced plausible text. Circular 41 has an image-only relief window. Claim ending 3895 has loss 30 Nov, notification 15 Dec. Apply each circular against its own clock.
- Text extraction can collapse labels C1–C4 onto one line and split endorsement IDs across lines. Compare positions against rendered text. Rate card 20 contains an embedded table despite selectable body text.
- Workbook 26 uses ROUND on a base cell times a reference to hidden Multipliers. Rates_2025_superseded is very hidden. G-180 is tier 3. Painting is 2,400 × 0.85. Export 24 decodes as Windows-1252 with semicolon delimiters. Keep it out of search and logs.
- Manual §§2, 4, 6, 8–14 and Annexure C define precedence, authorization, corrections and exceptions. §9.4 masks Aadhaar even for managers. §9.5 limits valid delegates to status and payable. §10.4 restricts passwords. §2.8 requires a fresh copy for illegible evidence. G-185 has multiple suspensions and reinstatements. G-220 has a retroactive correction.
- Public caller-supplied roles are impersonable by design. Separate synthetic and real trust boundaries. Provider throttling, expired balances and absent models must leave local evidence paths operational.
