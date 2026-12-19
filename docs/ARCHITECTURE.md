# One decision, two entry points

Read the [use cases](uml/use-case.mmd), [logical data model](uml/data-model.mmd) and [request sequence](uml/activity-flow.mmd) in Mermaid. The nine uppercase kit tables through STAFF stay read-only. The remaining entities describe separate index, identity and context stores. A policy-wide grant expands only to covered claims.

```mermaid
flowchart LR
  Files["LaneSure files"] --> Parse["Offline extraction and visual checks"]
  Parse --> Index["Clauses, terms and dated links"]
  UI["Astryx chat and voice"] --> Session["Verified UI session"]
  Session --> Gate["Scope and intent"]
  Runner["Synthetic POST /ask"] --> Gate
  Gate --> Query["Bound read-only queries"]
  Query --> DB[("SQLite")]
  Gate --> Search["Lexical retrieval with synonyms and links"]
  Index --> Search
  DB --> Decide["Rules and exact arithmetic"]
  Search --> Decide
  Decide --> Check["Check evidence and mask"]
  Decide -.-> Draft["Optional redacted model draft"]
  Draft --> Check
  Check --> Output["JSON, evidence and safe speech"]
```

## Railway deployment

One HTTPS domain routes the UI, voice requests and public synthetic API to the same FastAPI container. Only the dedicated session and counter database uses the Railway volume at `/state`. The claims snapshot, prebuilt index and static assets ship together. The CLI and MCP integration stay on the operator’s machine. See [deployment steps](PLATFORM.md#railway-rollout).

## Walk one answer
For CL-26-0004802 an executive can read the claim. The policy began 27 October 2026, so v4 governs. From 26 November 2024 to 17 December 2026 there are 24 completed months. The radiator and door total ₹29,900 at 10% depreciation. The mirror is ₹7,600 at 40%. Wear totals ₹6,030. Add ₹6,000 labour, leave out ₹1,800 consumables, subtract ₹1,500 compulsory and ₹0 voluntary. **₹37,500 − ₹6,030 + ₹6,000 − ₹1,500 = ₹35,970.** The result cites v4 C3–C6, C8 and Schedules A/B plus claims, policies and claim_items. A foreign customer asking the same question stops at the ownership check.

This is a regression example. No claim IDs belong in production branches. See [SRD](SRD.md) for contracts and [PLAN](PLAN.md) for build order.
