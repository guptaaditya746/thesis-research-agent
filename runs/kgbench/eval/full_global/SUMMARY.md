# Full comparison, 181 questions (H01–H10), whole-corpus scoring
Judge sentence-windows-v3 (frozen), scorer 8dae2ac, gold fixes v1 ab079ba48449 (F001–F010). Gold v2 rescoring: ../full_global_gold (other session). Model claude-haiku-5-5.

| system | claim cov. | caveat cov. | rubric complete | contradiction flags | complete evidence (shown / cited) | median source tokens (shown / cited) | cost |
|---|---|---|---|---|---|---|---|
| N autonomous | 0.714 | 0.256 | 51 | 56 | 138 / 121 | 2249 / 670 | $1.51 |
| N llm-protocol | 0.685 | 0.265 | 49 | 64 | 142 / 126 | 3273 / 848 | $2.53 (incl. $0.18 protocols) |
| PaperQA2 | 0.743 | 0.390 | 52 | 71 | 168 / n.a. | 8618 / n.a. | $1.80 |

Paired claim-coverage difference vs PaperQA2 (bootstrap 10k, seed 0):
- N autonomous: -0.028, 95% CI [-0.087, 0.032]; N better on 31, PaperQA2 better on 45.
- N llm-protocol: -0.058, 95% CI [-0.118, 0.003]; N better on 30, PaperQA2 better on 54.
No non-inferiority margin was fixed in advance. Contradiction = hand-review flag only (v3).
Source files: score_*.json, ../pqa_records, ../full_n_*/answers.
