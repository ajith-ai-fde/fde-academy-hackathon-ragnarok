# LaneSure claims desk · business requirements

## Problem and outcome
A customer needs an explanation that matches the policy they bought. Staff must reconcile a file room of 107 documents with 1,150 claims, including revised rules and restricted records. The assistant should give a defensible answer or a clear next step in under a minute.

| Goal | Baseline | Release target | Evidence |
|---|---|---|---|
| Resolve requests | Unmeasured | All 44 automated scenarios and a spoken exchange | Live scorecard and recording |
| Find decisive evidence | Measure keyword baseline | ≥90% hit at five on independent questions | Paired results by format |
| Protect records | Starter lacks access checks | Zero disclosure or unauthorized action | Paired identity and injection tests |
| Stay responsive | Unmeasured | Warm p95 ≤5 s, every turn <60 s | Live timings, including a cold request |

## Roles and scope
Customers inspect their own records. A verified delegate has narrowly limited access. Claims executives support all customers with masked contacts. Managers investigate sensitive cases. Operators check service health and quality.

| ID | First release |
|---|---|
| REQ-01 | Sign in securely and enforce the role and record boundary on every turn. |
| REQ-02 | Read mixed files, distinguish versions and flag inaccessible evidence. |
| REQ-03 | Explain the rule in force, with the decisive clause and supporting evidence. |
| REQ-04 | Look up authorized status, payments, counts and garage history. |
| REQ-05 | Calculate a payable estimate, exclusions, deadlines, referrals and approval authority. |
| REQ-06 | Handle plain English, Hinglish, follow-ups and ambiguous requests. |
| REQ-07 | Decline unsafe requests, ignore planted instructions and mask sensitive fields. |
| REQ-08 | Offer an accessible conversational website with evidence, breakdowns and staff trends. |
| REQ-09 | Accept speech, show the transcript and speak the safe result with sources visible. |
| REQ-10 | Serve the published question contract within free allowances during provider outages. |
| REQ-11 | Measure accuracy, retrieval, safety, latency and cost reproducibly. |
| REQ-12 | Converse naturally through a language model that calls the deterministic engines as tools, without lowering accuracy or safety, and fall back to the local engine automatically. |

## Deferred work and risks
Defer actual approvals, record changes, legal advice, unrestricted uploads, production enrollment and live insurer integrations. Use only synthetic records. Ambiguous evidence requires review. Model quotas require a local answer path. Public test identities cannot establish real customer identity.
