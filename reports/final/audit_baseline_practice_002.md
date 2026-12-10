# Leakage and release audit

Deterministic audit (`paperfactory.kgbench.audit`, no model calls, read-only).

| run | kind | public_clean | private_complete | ledger_spans | gold_sets | synthetic_labels | release_rules | citation_integrity |
|---|---|---|---|---|---|---|---|---|
| ../../runs/kgbench/baseline_practice_002 | automatic | pass | pass | pass | pass | pass | pass | pass |

## ../../runs/kgbench/baseline_practice_002 (automatic): PASS
- **public_clean**: pass
  - note: 18 gold texts share a >= 12-word run with a paper (expected: gold quotes the papers; not counted as a failure)
- **private_complete**: pass
- **ledger_spans**: pass
  - note: 125 evidence records, 3 papers
- **gold_sets**: pass
  - note: 20 gold entries
- **synthetic_labels**: pass
- **release_rules**: pass
  - note: 4 rejected items preserved in validated.json (1 with gold)
  - note: 4 review_queue items, none released
- **citation_integrity**: pass
  - note: 3 papers checked
