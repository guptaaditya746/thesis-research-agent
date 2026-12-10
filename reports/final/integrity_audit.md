# Integrity audit: evidence pruning, ids, release gate, re-export

Date: 2026-12-09. Deterministic audit (`uv run python -m paperfactory.kgbench.audit <run_dir>`), no model calls.

## Audit table (before = old dirs, after = new `*_reexport` dirs)


| run | kind | public_clean | private_complete | ledger_spans | gold_sets | synthetic_labels | release_rules | citation_integrity |
|---|---|---|---|---|---|---|---|---|
| ../../runs/kgbench/curated_fixture_b/run3 | curated fixture | pass | pass | pass | fail | pass | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run4 | curated fixture | pass | pass | pass | fail | pass | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run3_reexport | curated fixture | pass | pass | pass | pass | pass | pass | pass |
| ../../runs/kgbench/curated_fixture_b/run4_reexport | curated fixture | pass | pass | pass | pass | pass | pass | pass |

Old dirs `run3`, `run4`: gold_sets fails with `unknown evidence ref E0xx` (essential_qualifications / optional_context
ids were pruned out of ledger.json; e.g. run4 first items: Q01/essential_qualifications[0] E008, Q02 E016/E017,
Q04 E028, Q07 optional_context E044/E045, Q08 E050-E053). Old dirs are untouched.
New dirs: all 7 checks pass. ledger.json grew from 89 to 124 (run3) and 86 to 122 (run4) records. The cited passages
(paper, passage) of every gold item equal the old gold's; reference answers are identical (checked against the
full ledger in stages/validated.json). Two re-exports of run4 give byte-identical gold.json and ledger.json.

## Findings and fixes

1. Pruning (generate.py `gold_evidence_ids`, `prune_ledger`): the keep-set covers required propositions, essential
   qualifications and optional context, every alternative set (outer OR) and every id in a set (inner AND). The
   remaining gap was that a cited id missing from the full ledger was dropped silently; now `prune_ledger` raises
   a StageError.
2. Nondeterministic ids: `benchmark.add_refs` hands out `E{len+1}` and the parallel gold repair adds records in
   completion order. New `generate.canonical_ids` renumbers (ledger, gold, validation, candidates, text in the
   report) to E001.. by (paper, passage number) after validation. Idempotent, ids stay opaque so old artifacts
   read as before, stage cache keys are unchanged (renumbering is after the cached `validated` stage), so no
   cache reuse is lost. `annotations.build_ledger` ids are made sequentially in deterministic order: unchanged.
3. Release gate: `_write_outputs` did not run the audit. Now it runs `audit.audit(out)` after writing; the manifest
   gets `integrity: pass|fail` (+ `integrity_failed_checks`) and status `ok` becomes `integrity_failed` when any
   check fails or the audit crashes. `curated_fixture` is now passed into `_write_outputs` (`extra=`) so the audit
   sees the right kind (before, it was set only after the audit would have run).
4. Re-export: new `generate.reexport(src, dst)` (pure Python over saved private/stages and public papers; the
   ask function raises). Manifest of both new dirs: calls total 0, new_calls 0, tokens 0, `reexport_of` set,
   `status: ok`, `integrity: pass`. Command: `uv run python -c "from pathlib import Path; from paperfactory.kgbench import generate as g; g.reexport(Path('SRC'), Path('DST'))"`.
5. Q17/Q18 in run4: not a bug. validated.json lists all 22 questions that passed validation (status kept) with gold;
   `select(n=20)` caps the release at `n_questions=20`, so gold.json, questions.json and manifest
   `questions_kept` hold 20. The audit already notes "2 questions have status kept but were not released". The
   re-export keeps the same 20 and the same cap. (If the 2 should be released, raise `--questions`.)

## Tests

`src/paperfactory/tests/kgbench/test_integrity.py` (new, 9 tests) and `conftest.py` (stubs the release audit for
the old fake-ledger generator tests). `uv run pytest src/paperfactory/tests/kgbench -q`: 285 passed (one earlier
parallel run showed unrelated order-dependent failures in test_validation / test_gold_semantics while the machine
was loaded; serial `-n0` and two parallel reruns were green). `ruff check src/paperfactory/kgbench` green.
