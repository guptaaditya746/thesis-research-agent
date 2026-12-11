# Old vs new gold (11 Dec 2026)

Same answers, same judge (sentence-windows-v3, scorer 75ef42e, CPU; CPU = GPU on the same gold).
Gold v1 = gold_fixes.v1.json (10 verdict fixes); v2 = gold_fixes.json (+106 audited evidence sets).
Only retrieval metrics can change; answer metrics are identical by construction and were identical.

| Run | complete_evidence v1 | v2 | other changes |
|---|---|---|---|
| N auto | 138 | 140 | none |
| N llm-protocol | 142 | 143 | none |
| PaperQA2 | 168 | 169 | none |
| N auto, cited only | unchanged | | find_recall IQR 0.78-1.0 -> 0.83-1.0 |
| N llm-protocol, cited only | unchanged | | none |

Effect of the extension: +1 or +2 questions per system, the same direction for every system; the ranking does not change.

# Gold v3 (review decisions, 11 Dec 2026; GPU, scorer 5afd2a0)

v3 = v2 + 26 review fixes (10 questions revised) + 3 questions excluded from the main score.
All 181 = every question; main = 178 (H01_Q03, H05_Q04, H08_Q07 excluded as ambiguous).

| Run | complete_evidence v2 -> v3 (main) | claim coverage v2 -> v3 (main) | caveat coverage v2 -> v3 (main) |
|---|---|---|---|
| N auto | 140 -> 137 (135) | 0.714 -> 0.709 (0.707) | 0.256 -> 0.252 (0.259) |
| N llm-protocol | 143 -> 141 (139) | 0.685 -> 0.683 (0.683) | 0.265 -> 0.261 (0.269) |
| PaperQA2 | 169 -> 167 (165) | 0.743 -> 0.737 (0.738) | 0.390 -> 0.385 (0.396) |

Revisions add required content, so every system drops slightly; the order between systems does not change.
Runtime on GPU: N 39 s, PaperQA2 121 s (CPU: 186 s, 656 s).

# Gold v4 (= v3 + R027, Table 2 evidence for H06_Q25), frozen 11 Dec 2026

No summary number changed from v3. Frozen label: see runs/kgbench/eval/judge_freeze.json.
