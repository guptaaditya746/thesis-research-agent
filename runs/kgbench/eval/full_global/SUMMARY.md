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

## Cross-group questions (gold v1)
59 of 181 questions have a candidate passage in another group's papers (validation/candidates_v1/all.json, BM25 top 10).
Citing another group's paper there may be correct.

| system | claim cov. cross (59) | claim cov. rest (122) | answers citing another group's paper |
|---|---|---|---|
| N autonomous | 0.765 | 0.690 | 6 of 181 |
| N llm-protocol | 0.643 | 0.705 | 19 of 181 |
| PaperQA2 | 0.720 | 0.753 | n.a. (no claim-level cites) |

## Traceability (trace-v1, experiments/kgbench-eval/trace_score.py; NLI judge model as above, no gold used)
Is each cited statement entailed by the text it cites? N: claims with exact spans (all 16,169 spans verified
against file text and sha256). PaperQA2: answer sentences; its chunk labels cannot be mapped to text, so the
cited text is all its kept contexts from the cited paper(s). Control "paper-level": N claims checked against all
text N was shown from the cited papers, the same granularity as PaperQA2.

| system | statements | supported (own cites) | supported (paper-level) | median cited chars | exact offsets |
|---|---|---|---|---|---|
| N autonomous | 1171 claims | 0.583 | 0.685 | 644 / 7373 | yes (100%) |
| N llm-protocol | 1510 claims | 0.507 | 0.632 | 634 / 9261 | yes (100%) |
| PaperQA2 | 1719 sentences | n.a. | 0.664 | 17993 | no |
N by claim type (own cites, autonomous): reported 0.64, inferred 0.26, derived 0.06 (derived claims rest on a
calculation, which NLI cannot check). PaperQA2: 72.8% of sentences carry their own citation, 96.7% after
taking the next citation in the paragraph.
