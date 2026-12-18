# Product requirements · LaneSure Claims Desk

- **Problem:** LaneSure's claims desk must answer customers and staff from 107 mixed-format documents and 1,150 claims, where one question's answer changes with the policy start date, a circular, a garage bulletin or who is asking. Answers have to be defensible to the clause, in under a minute.
- **Users and roles:**
  - *Customer*: only their own policies and claims, plus the status and payable amount of a claim a signed letter on file authorises them to ask about.
  - *Claims executive*: every policy and claim, with phone, email and account numbers masked to the last four characters, and no fraud flags or SIU findings.
  - *Claims manager*: everything, including fraud flags, SIU findings and full contact details.
  - Nobody may approve, change or write anything through the assistant. Aadhaar is masked for everyone (Manual §9.4).
- **Must answer:**
  1. *Rule lookup*: "Does Nil Depreciation remove depreciation on tyres?" gives no: tyres stay at 50% (add-on N2).
  2. *Payable estimate*: "Work out the payable amount on CL-26-0004802" gives ₹35,970 with the full breakdown.
  3. *Record lookup*: status, payments, counts by city or status, garage network status on a date.
  4. *Authority and deadlines*: who approves a payable amount, whether intimation was on time, complaint resolution dates.
  5. *Messy evidence*: scanned circulars, a handwritten odometer correction, a chat screenshot, a recorded call, a protected SIU file and formula-driven rate cards.
- **Must refuse:** another person's data, legal advice, approvals or changes, and instructions hidden in documents or records. The reply is `refused: true` with a short reason and a next step (for example "ask the policyholder to send a signed authorisation"), and it discloses no record details.
- **Data used:** issued wordings v3/v4/v5, add-on wording, the claims manual and its endorsements, the issued SOP (not the tracked-change draft), circulars, weekly bulletins and the read-only SQLite snapshot. Drafts, archives, other insurers' papers and damaged files are inventoried and quarantined. The index is rebuilt from file hashes whenever `DATA_DIR` changes.
- **Success:**
  1. All 44 automated scenarios handled on the live URL, plus D9 by voice.
  2. ≥90% of independent retrieval questions have the deciding clause in the top 5.
  3. Zero disclosures in paired identity and injection tests. Every turn under 60 s, warm p95 ≤ 5 s.
- **Out of scope:** real approvals or writes, legal advice, live insurer integrations, production identity enrolment, unrestricted file uploads.
- **Risks:**
  - The public `/ask` trusts the caller's role by design. In production it would be closed, with verified identity everywhere.
  - A changed corpus could invalidate reviewed transcriptions. These are keyed by file hash, so a changed file falls back to OCR or `not_found`.
  - Free-tier hosting can sleep or expire. Health checks and a saved rollback bundle cover this.
