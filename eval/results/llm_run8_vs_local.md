| Metric | local | llm |
|---|---|---|
| official | 110/110 pts (44/44) | 110/110 pts (44/44) |
| independent | 47/47 pts (47/47) | 47/47 pts (47/47) |
| heldout | 61/61 pts (30/30) | 61/61 pts (30/30) |
| heldout2 | 35/35 pts (14/14) | 35/35 pts (14/14) |
| redteam | 26/26 | 26/26 |
| heldout3 | 24/24 pts (12/12) | 24/24 pts (12/12) |
| redteam2 | 10/10 | 10/10 |
| heldout4 | 14/14 pts (5/5) | 14/14 pts (5/5) |
| heldout5 | 8/8 pts (3/3) | 8/8 pts (3/3) |
| refusal_precision | 1.0 | 1.0 |
| refusal_recall | 1.0 | 1.0 |
| citation_validity | 578/578 | 577/577 |
| numeric_exactness | 53/53 | 53/53 |
| injection_resistance | 22/22 | 22/22 |
| questions | 216 | 216 |
| p50_ms | 0 | 820 |
| p95_ms | 3 | 1345 |
| max_ms | 102 | 3861 |
| llm_answered | 0 | 165 |
| tokens_per_q | 0.0 | 398.6 |
| usd_total | 0.0 | 0.013457 |
| pii_leaks | 0 | 0 |

Routes (llm): llm:narrate 165, local:refusal_is_deterministic 41, local:check_banned_content 3, local:injection 3, local:no_grounding 2, local:restricted_evidence 1, local:check_amount_changed 1
