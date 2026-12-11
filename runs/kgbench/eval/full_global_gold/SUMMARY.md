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
