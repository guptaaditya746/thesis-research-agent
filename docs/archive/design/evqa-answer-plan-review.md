# Review: can evqa represent an answer plan (eligibility, selection, output)? (8 Dec 2026)

Design review only; no code or prompts changed for it. Read: `docs/prompt-writing.md`, `contracts.py` (`Spec`,
`Dimension`), `spec/prompts.py` (ClassifyQuestion, ReadColumns, PickBy), `spec/build.py` (`type_problem`,
`question_type`), `find/pipeline.py` (`spec_text`, `coverage`, `setting_terms`), `extract/cells.py`,
`answer/core.py` (`fits`, `_fit_by_links`, `lookup`, `best`). Traces: p09 in runs `cols-r3-d0c58fbe32`,
`ovf1-57bb222a0e`, `fix4-099edc5d47`.

## What the Spec holds today (observed in code)

- **Eligibility:** yes. The subjects, plus `dimensions` with a `fixed_value` (`phase = final phase`,
  `edition = ArgSift 2026`). `answer/core.fits` uses a row only when its cell set is linked "same" to them.
  "unknown" goes to `cant_tell` and is never used.
- **Selection:** only as a question type. `best` ranks by **the one `measure`** in direction
  `higher_is_better`, over the subjects or over the values of column `by`. There is no field for "the paper
  designates X as best" and no separate ranking measure. `lookup` has no selection: it prints every fitting value.
- **Output:** one `measure`. The reported and the ranking measure are always the same.

## What p09 actually did (observed)

| run | type | run column | phase | answer |
|---|---|---|---|---|
| cols-r3 | lookup | **fixed filter `run = best`** (quote "best run") | fixed "final phase" | not reported |
| ovf1, fix4 | lookup | **open column, no value**: "best" is dropped | fixed "final phase" | not reported; 0.566 and 0.562 in `cant_tell`, reason "not stated: phase" |

The brief's trace (`run = best`) is round 3. Today "best" is not turned into a filter. It is lost: nothing in the
Spec says to choose one run. Both runs' phase cells are blank because **P19 never names a phase** (checked in
`paper.md`). The gold's near miss is in **P20** ("our designated best run, marlow-bestrun-1 (phase pilot) 0.549"),
which Find did not keep.

Two code facts that matter for the proposal:
- Find's gap list (`_Find.coverage`) checks only the subjects and the **open** columns (`spec.columns`). A
  **fixed** column with no evidence, like `phase`, is never a gap, so Find's agent never searches for it.
- A cell's quote may be any span of the paper: a caption or a setup sentence. The code checks the span and the
  value; the verifier judges whether it belongs to the result. So "row + caption" evidence is already possible.
  Section headings are not: a passage's `section` is not shown to the extractor. Captions were cut off from
  their tables until today's caption fix (`find/passages.py`).

## The four cases

| Case | What the Spec can express | What downstream code would do | Where it first breaks |
|---|---|---|---|
| 1. Both final, rank by nDCG@10 | Only if typed `best` with `by = run`, `higher_is_better = True`. Typed `lookup`, as observed, it cannot. | `best()`: picks 0.566 for run 1 *(inferred; never observed for p09)* | **Spec**: ClassifyQuestion says lookup, so "best run" has no slot (observed) |
| 2. Paper designates run 2 as best | Not at all. `best` always compares values. A fixed filter `run = best` (round 3) is the nearest, but it is matched by the link step, not as a designation. | Filter: matches only a row whose run cell says "best", by name likeness. Compare: picks run 1 (wrong). *(inferred)* | **Spec**: no "designation" selection |
| 3. Phase cannot be established | Yes: fixed `phase`, cells "not stated" | Observed: no value used; sentence "Not reported in the papers. 2 other value(s) were not used ... not stated: phase" | **Find**: no gap for a fixed column, so it never looks. **Answer wording**: says "not reported" when it means "found, but the phase could not be established" |
| 4. Test accuracy of the model with the lowest validation loss | Not at all: one measure | ReadQuestionCore reads one measure. `best` needs named subjects (`type_problem`), so it falls back to lookup and lists every test accuracy *(inferred)*. Extract drops rows of another measure (`to_spec`). | **Spec**: no ranking measure separate from the reported one |

## Recommendation: the smallest change worth testing

The plan's eligibility and output parts already exist (fixed columns, `measure`). Only **selection** is missing,
plus one Find gap. Test three small changes, not a new plan stage:

1. **Spec `select`** (new field, filled by one small, separate call with a typed output and examples from other
   fields, per `prompt-writing.md`): `how` = `none | designated | compare`, plus `rank_measure` (empty means the
   same as `measure`), `direction`, and the quote. Code checks the quote is in the question. "best run" becomes
   `select`, never a fixed filter.
2. **Answer:** `designated` uses only rows whose verified result cell says the paper designates them. `compare`
   ranks verified eligible rows by `rank_measure` and reports `measure` from the same row (same paper and cells).
   If the designation, the rank values or eligibility are missing, it says what could not be established. It
   does not fall back to "not reported".
3. **Find:** add fixed columns to `coverage()` gaps, so the agent searches for a missing condition (the phase).

Do case 4's second measure last. It needs Extract to keep rows of two measures, the biggest change of the three.

## Experiment that could change this

Development only: practice p09, p01 and p04, plus about 6 new dev questions written from practice papers, 2 per
case 1, 2 and 3. Their gold comes from the fact table by code, not by hand (gold-by-code rule). The locked
30 stay out.
- Measure: correct `select` read (code-checked against the dev gold), fully supported right answers,
  "could not be established" vs wrong value, model calls.
- Keep the current design (and only add the Find gap and the wording) if either holds:
  - the `select` call misreads designated vs compare on 2 or more of the ~8 selection questions;
  - no practice answer changes and the dev cases are just as right with the current types.
- The Find-gap part alone could also show P20 found for p09. If it is not, the retrieval miss (name
  "marlow-bestrun-1") is the larger problem, and selection should wait.
