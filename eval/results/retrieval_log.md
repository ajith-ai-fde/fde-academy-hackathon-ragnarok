# Retrieval measurements (eval/retrieval.jsonl, 28 labelled questions, k = 5)

Command: `python -m eval.retrieve --variants bm25,hybrid,linked --questions eval/retrieval.jsonl`

| Run (19 Dec 2026, local) | bm25 hit@1 / @5 | hybrid hit@1 / @5 | linked hit@1 / @5 |
|---|---|---|---|
| 1. Clause-level units, no document titles | 39.3% / 64.3% | 50.0% / 71.4% | 50.0% / 78.6% |
| 2. + contextual document title on every unit, "late"/"route" synonyms | 35.7% / 78.6% | 50.0% / 85.7% | 50.0% / 92.9% |

Run 2 by kind (linked, hit@5): text PDF 100% (11), scan 100% (5), image 100% (3), spreadsheet 100% (3), Word 100% (3),
markdown 100% (1), audio 0% (2): the WAV had no transcript in this run.
| 3. + light stemming, stronger authority weights (bulletin 0.8x), "procedure" -> SOP synonym | 35.7% / 71.4% | 57.1% / 82.1% | 57.1% / 89.3% |

Run 3 trades one Word question out of the top 5 (R25: SOP section 2 loses to Manual 10.4 and wording F2, which also talk about
discussing a claim) for +7 points of hit@1 (more questions get the deciding clause first). Kept: the answer engine uses rank 1.

## Run 4 · 19 Dec 2026 00:38 IST · reviewed helpline transcript

The recording was transcribed locally with faster-whisper base.en and reviewed against the database (surname, claim number, brand corrected). Index 00e201e63a5c, 788 units.

| Variant | hit@1 | hit@5 |
|---|---|---|
| bm25 | 39.3% | 78.6% |
| hybrid | 60.7% | 89.3% |
| linked | 60.7% | 96.4% |

Audio 2/2 now found. Remaining miss: one Word question (SOP section 2).
