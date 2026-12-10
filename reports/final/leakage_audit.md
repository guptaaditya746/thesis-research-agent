# Leakage and release audit

Deterministic audit (`paperfactory.kgbench.audit`, no model calls, read-only).

Coverage: every run under runs/kgbench with public/questions.json. All five are curated fixtures (curated_fixture_b); no automatic run has a public/questions.json (collection_001 and pilot_* have no released questions file, so they are not audited). Replay: `uv run python -m paperfactory.kgbench.audit <run_dir>... --md reports/final/leakage_audit.md`.

Key findings: (1) gold essential_qualifications/optional_context cite evidence ids absent from the ledger (run3, run3a, run4); (2) run2 and run2_baseline citation_fidelity gold has no citing_paper/cited_paper, so the both-papers rule cannot be checked; (3) run3/run3a/run4 have questions with status kept in validated.json that were not released (selection cap, noted, not a failure). Leakage checks (public_clean, synthetic_labels, ledger_spans, private_complete) pass everywhere.

| run | kind | public_clean | private_complete | ledger_spans | gold_sets | synthetic_labels | release_rules |
|---|---|---|---|---|---|---|---|
| ../../runs/kgbench/curated_fixture_b/run3 | curated fixture | pass | pass | pass | fail | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run2 | curated fixture | pass | pass | pass | fail | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run3a_gold_semantics | curated fixture | pass | pass | pass | fail | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run4 | curated fixture | pass | pass | pass | fail | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run2_baseline | curated fixture | pass | pass | pass | fail | pass | pass |

## ../../runs/kgbench/curated_fixture_b/run3 (curated fixture): FAIL
- **public_clean**: pass
  - note: 30 gold texts share a >= 12-word run with a paper (expected: gold quotes the papers; not counted as a failure)
- **private_complete**: pass
  - note: idea.json absent: curated fixture has no research idea (accepted)
- **ledger_spans**: pass
  - note: 89 evidence records, 3 papers
- **gold_sets**: fail
  - note: 20 gold entries
  - offending: Q01/essential_qualifications[0]: unknown evidence ref E008
  - offending: Q02/essential_qualifications[0]: unknown evidence ref E016
  - offending: Q02/optional_context[0]: unknown evidence ref E017
  - offending: Q04/essential_qualifications[0]: unknown evidence ref E028
  - offending: Q08/essential_qualifications[0]: unknown evidence ref E050
  - offending: Q08/essential_qualifications[1]: unknown evidence ref E051
  - offending: Q08/optional_context[0]: unknown evidence ref E052
  - offending: Q08/optional_context[0]: unknown evidence ref E053
  - offending: Q09/essential_qualifications[0]: unknown evidence ref E058
  - offending: Q09/essential_qualifications[1]: unknown evidence ref E059
  - offending: Q09/optional_context[0]: unknown evidence ref E060
  - offending: Q10/essential_qualifications[0]: unknown evidence ref E063
  - offending: Q10/essential_qualifications[1]: unknown evidence ref E064
  - offending: Q10/optional_context[0]: unknown evidence ref E065
  - offending: Q12/essential_qualifications[0]: unknown evidence ref E070
  - ... and 27 more
- **synthetic_labels**: pass
- **release_rules**: pass
  - note: 2 questions have status kept but were not released: ['Q07', 'Q18']
  - note: 0 rejected items preserved in validated.json (0 with gold)
  - note: 0 review_queue items, none released

## ../../runs/kgbench/curated_fixture_b/run2 (curated fixture): FAIL
- **public_clean**: pass
  - note: 25 gold texts share a >= 12-word run with a paper (expected: gold quotes the papers; not counted as a failure)
- **private_complete**: pass
  - note: idea.json absent: curated fixture has no research idea (accepted)
- **ledger_spans**: pass
  - note: 82 evidence records, 3 papers
- **gold_sets**: fail
  - note: 15 gold entries
  - offending: Q11: citation_fidelity gold names no citing_paper/cited_paper
  - offending: Q12: citation_fidelity gold names no citing_paper/cited_paper
- **synthetic_labels**: pass
- **release_rules**: pass
  - note: 7 rejected items preserved in validated.json (7 with gold)
  - note: 1 review_queue items, none released

## ../../runs/kgbench/curated_fixture_b/run3a_gold_semantics (curated fixture): FAIL
- **public_clean**: pass
  - note: 29 gold texts share a >= 12-word run with a paper (expected: gold quotes the papers; not counted as a failure)
- **private_complete**: pass
  - note: idea.json absent: curated fixture has no research idea (accepted)
- **ledger_spans**: pass
  - note: 86 evidence records, 3 papers
- **gold_sets**: fail
  - note: 20 gold entries
  - offending: Q01/essential_qualifications[0]: unknown evidence ref E006
  - offending: Q02/essential_qualifications[0]: unknown evidence ref E014
  - offending: Q02/essential_qualifications[0]: unknown evidence ref E015
  - offending: Q02/essential_qualifications[0]: unknown evidence ref E132
  - offending: Q02/optional_context[0]: unknown evidence ref E016
  - offending: Q04/essential_qualifications[0]: unknown evidence ref E028
  - offending: Q04/optional_context[0]: unknown evidence ref E029
  - offending: Q05/optional_context[0]: unknown evidence ref E037
  - offending: Q05/optional_context[1]: unknown evidence ref E038
  - offending: Q07/essential_qualifications[0]: unknown evidence ref E046
  - offending: Q09/essential_qualifications[0]: unknown evidence ref E056
  - offending: Q09/essential_qualifications[1]: unknown evidence ref E057
  - offending: Q09/essential_qualifications[2]: unknown evidence ref E058
  - offending: Q09/optional_context[0]: unknown evidence ref E059
  - offending: Q10/essential_qualifications[0]: unknown evidence ref E062
  - ... and 35 more
- **synthetic_labels**: pass
- **release_rules**: pass
  - note: 2 questions have status kept but were not released: ['Q08', 'Q17']
  - note: 0 rejected items preserved in validated.json (0 with gold)
  - note: 0 review_queue items, none released

## ../../runs/kgbench/curated_fixture_b/run4 (curated fixture): FAIL
- **public_clean**: pass
  - note: 30 gold texts share a >= 12-word run with a paper (expected: gold quotes the papers; not counted as a failure)
- **private_complete**: pass
  - note: idea.json absent: curated fixture has no research idea (accepted)
- **ledger_spans**: pass
  - note: 86 evidence records, 3 papers
- **gold_sets**: fail
  - note: 20 gold entries
  - offending: Q01/essential_qualifications[0]: unknown evidence ref E008
  - offending: Q02/essential_qualifications[0]: unknown evidence ref E016
  - offending: Q02/optional_context[0]: unknown evidence ref E017
  - offending: Q04/essential_qualifications[0]: unknown evidence ref E028
  - offending: Q07/optional_context[0]: unknown evidence ref E044
  - offending: Q07/optional_context[1]: unknown evidence ref E045
  - offending: Q08/essential_qualifications[0]: unknown evidence ref E050
  - offending: Q08/essential_qualifications[1]: unknown evidence ref E051
  - offending: Q08/optional_context[0]: unknown evidence ref E052
  - offending: Q08/optional_context[0]: unknown evidence ref E053
  - offending: Q09/essential_qualifications[0]: unknown evidence ref E058
  - offending: Q09/essential_qualifications[1]: unknown evidence ref E059
  - offending: Q09/optional_context[0]: unknown evidence ref E060
  - offending: Q10/essential_qualifications[0]: unknown evidence ref E063
  - offending: Q10/essential_qualifications[1]: unknown evidence ref E064
  - ... and 28 more
- **synthetic_labels**: pass
- **release_rules**: pass
  - note: 2 questions have status kept but were not released: ['Q17', 'Q18']
  - note: 0 rejected items preserved in validated.json (0 with gold)
  - note: 0 review_queue items, none released

## ../../runs/kgbench/curated_fixture_b/run2_baseline (curated fixture): FAIL
- **public_clean**: pass
  - note: 25 gold texts share a >= 12-word run with a paper (expected: gold quotes the papers; not counted as a failure)
- **private_complete**: pass
  - note: idea.json absent: curated fixture has no research idea (accepted)
- **ledger_spans**: pass
  - note: 82 evidence records, 3 papers
- **gold_sets**: fail
  - note: 15 gold entries
  - offending: Q11: citation_fidelity gold names no citing_paper/cited_paper
  - offending: Q12: citation_fidelity gold names no citing_paper/cited_paper
- **synthetic_labels**: pass
- **release_rules**: pass
  - note: 7 rejected items preserved in validated.json (7 with gold)
  - note: 1 review_queue items, none released
