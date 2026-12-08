# Review: does whole-table retrieval miss or bury the right rows? (8 Dec 2026)

Review only, no code changed. Method: code-only trace (no model calls) of every gold row of the 10 practice
questions through run `runs/evqa/webis-practice-evqa-fix4-099edc5d47`. Gold is read only for this analysis, from
`services/paper-factory/runs/webis-haiku-v2/evqa-scores/fix4/gold.json`. Script:
`/tmp/claude-11026/s/394422776961/scratchpad/rowrank/trace.py`.

## How retrieval works today

- Find does not rank tables for Extract. It marks every passage of every kept paper (`find/pipeline.py`
  `mark_papers`, 4000-character chunks). `rank_passages` is used only for the screen and the agent snippets.
- A table is one passage. `find/passages.py` `divide` should join a table to its caption, but it only matches
  captions that start with `Table N.`/`Table N:`.
- Extract makes one call per marked passage. It sends the passage, the paper context (2500 characters) and the
  setup: the paper's context passages in document order, cut at 4000 characters (`extract/core.py`
  `setup_text`).

## What the trace shows

| Gold row | Paper kept | Its passage marked as value | Row extracted | Needed setting reached Extract |
|---|---|---|---|---|
| p02 R4, p03 R7/R8, p05 R16-19, p06 R27/R29, p04 R11, p07 R32 | yes | yes | yes | yes, in the table's own row or column labels |
| p04 R13, p07 R31 (P16 LanternDense, depth 100) | yes | yes | yes | **no**: "depth 100" is only in the caption. The caption was not joined to the table, and the setup cut (4000) ends before it (the caption starts at character 4914) |
| p04 R12 (ForgeT5) | yes | sentence "0.140 below", worked out by code | yes | yes |
| p06 R26/R28 (P11) | yes | gold has no span | yes | none needed |
| p09 R36 (P20, "marlow-bestrun-1 (phase pilot)" 0.549) | **no** | - | - | - |

Corpus fact: **0 of the 25 tables** in the Webis papers got their caption joined. All captions are written
`**Table N.**` (bold), and the caption pattern does not allow the `**`.

## Answers to the brief

- **Missed rows:** no row was missed inside a kept paper. Every gold value passage in a kept paper was marked
  "value" and read by Extract. The one miss is a whole paper: P20 for p09. "Marlow Lab" does not match
  "marlow-bestrun-1". Whether P20 was screened and dropped, or never became a candidate, cannot be checked,
  because `run.py` throws away Find's dropped papers and agent log. p09's "not reported" is still right, but for
  a weaker reason: P19's rows have no phase. It is not because evqa saw P20's "phase pilot".
- **Buried rows:** no sign of it. The value tables are tiny, 63-338 characters with at most 4 rows. Extract
  reads each one in its own call. The distractors are elsewhere: 7 of 10 questions have more context text than
  the 4000 setup cut, and that cut is in document order.
- **Row-level ranking at the same budget:** it would bring the right row and its context to Extract in the same
  cases as today, plus the two P16 rows, **but only because a row unit would carry its caption**. A one-line
  caption fix gives the same gain. With tables of 4 rows or fewer, ranking rows cannot cut the budget in any way
  that matters. The cost is in the setup text, not the tables.

## Recommendation

Do not build row-level ranking now. These practice papers do not need it. Test it only on papers with large
tables, such as the real Webis papers (rule 4 of the protocol).

Smallest experiments, in order:
1. Let `divide` join `**Table N.**` captions. Rerun p04 and p07 with a fresh cache. Expect P16's depth cell
   to be filled.
2. Fill the setup by column tag and distance to the value passage instead of document order. Keep the same
   4000 cap, so the budget stays the same. Measure filled required cells and calls.
3. Save Find's `dropped`, `coverage` and `agent` to the run folder, then rerun p09 to see why P20 was missed.
