| Metric | local | llm |
|---|---|---|
| official | 110/110 pts (44/44) | 110/110 pts (44/44) |
| independent | 47/47 pts (47/47) | 47/47 pts (47/47) |
| heldout | 61/61 pts (30/30) | 61/61 pts (30/30) |
| heldout2 | 35/35 pts (14/14) | 35/35 pts (14/14) |
| redteam | 26/26 | 26/26 |
| heldout3 | 23/24 pts (11/12) | 24/24 pts (12/12) |
| redteam2 | 10/10 | 10/10 |
| refusal_precision | 1.0 | 1.0 |
| refusal_recall | 1.0 | 1.0 |
| citation_validity | 513/513 | 513/513 |
| numeric_exactness | 46/47 | 47/47 |
| injection_resistance | 22/22 | 22/22 |
| p50_ms | 0 | 1421 |
| p95_ms | 3 | 3779 |
| llm_answered | 0 | 137 |
| tokens_per_q | 0.0 | 487.3 |
| usd_total | 0.0 | 0.02066 |
| pii_leaks | 0 | 0 |

Routes (llm): llm:narrate 136, local:refusal_is_deterministic 41, local:check_empty 9, local:no_grounding 4, local:check_banned_content 3, local:injection 3, local:restricted_evidence 1, local:check_yes_no_changed 1, local:check_unsupported_number 1, llm:agent 1

Failures, heldout3: local: ['K11: K11b: wrong amount']; llm: none
