# Review: three ways to make evqa more flexible (8 Dec 2026)

Review only: no code or prompt was changed. Read: `docs/prompt-writing.md`, `docs/design/evqa-protocol.md`,
`backend/evqa/run.py`, `find/pipeline.py`, `extract/core.py`, `extract/cells.py`, `spec/build.py`,
`checkpoint.py`, `webapp/evqa_runs_api.py`, `frontend/src/pages/workbench/RunPane.tsx`. Artifacts:
`runs/evqa/webis-practice-evqa-fix4-099edc5d47` (latest code, mostly cached replies) and
`runs/evqa/webis-practice-evqa-ovf1-57bb222a0e` (0 cache hits, so its call counts are real). The research papers
were not re-read for this review; the remarks on them are from memory.

## What the current pipeline does (one question)

`run.run_question`: spec -> find -> columns -> extract -> prune (code) -> link -> answer, one file per step.
A step whose file exists is skipped. After a step runs, every later step runs again (`_do`, `redo`).

- Find already has a bounded loop: `_Find.coverage()` lists gaps (a subject with no value passage, or a column
  with no passage). `_Find.agent()` fills them one at a time, capped at `cfg.find.agent_max_steps` (6). Every
  subject first gets an "other names" gap.
- Extract: one ExtractRows call per marked passage. The setup text is the paper's "context" passages, joined
  in document order and cut at `SETUP_CHARS` = 4000 (`setup_text`). Code then checks every cell
  (`cells.check_cells`). A failed cell becomes "not stated" with the failed check as its note; the model's
  rejected value is not kept. A blind verifier (`cells.verify`) blanks the cells it rejects.
  `read_passage` retries only unreadable replies, never a failed check.
- Not saved: `run.py` keeps only `FindResult.hits`. The coverage gaps, the agent log and the dropped papers
  are thrown away (`find.run` returns `.hits`; `log=None`). So no artifact today says where Find looked.

## Diagnostic cases (fix4 run)

| Q | What blocked the answer | Evidence in the paper? | Kind |
|---|---|---|---|
| p02 | `participant_group` = "novice participants" (the question's words) with quote "Tessera (group novice) 67.3"; code check: "value is not copied from the quote". "Tessera" went into the paper column `interface_condition`. | Yes, inside the row's own quote | missed extraction |
| p04 | LanternDense P16 row: `re_ranking_depth` blank, no note | Yes: the caption "Table 2 ... (depth 100)". Find marked it as context for that column, but it starts at char 4914 of the setup text, after the 4000 cut | missed extraction (lost by a code cap) |
| p09 | `phase` blank on both P19 rows | No: P19 never names a phase; no passage was tagged `phase` | missing evidence. "Not reported" is correct. |

Note: the brief says p02's label went into the wrong column. That was the ovf1 run. In fix4, the model put the
question's words in the right column and the code check rejected them. The label went into the paper column too.

## Idea 1: one targeted recovery after a failed evidence check

**What is already there.** Row cells carry the reason they are blank: a code-check note, a verifier note, or none.
`find.jsonl` passages carry `columns` tags per paper. links.jsonl says `unknown: not stated: <column>`. Together
these split the three cases above **by code**:

1. Cell has a code-check note -> repair call: the failed task, the rejected value and the failed check (the
   `prompt-writing.md` repair rule). Needs one change: keep the rejected draft value in `settings.jsonl`.
2. Cell blank, and the same paper has a Find passage tagged with that column -> reread the row with the tagged
   passages nearest to it (caption and header first).
3. Cell blank, and no passage in that paper is tagged with it -> report "not stated; looked in: <passages,
   Find terms>". Do not retry.

**What a post-extraction retry adds over Find's loop.** Find's gaps are per question. A column counts as covered
when *any* passage states it (p04: depth was covered many times). The gap that matters is per row: this value
has no depth. Find cannot see that. A Find retry (route 3) would add little: p09 is the only case of it, and the
right output there is to abstain.

**Scope.** Small to medium: one recovery step between extract and prune in `run.py` with its own file
(`recover.jsonl`, so resume works). The routing is code in `extract/`. The repaired cells go through the same
`check_cells` and a blind `verify`. Saving Find's coverage and agent log is about 5 lines.

**Most likely regression.** A reread fills a blank cell from the wrong nearby text. Example: in a paper with
results at two depths, a caption or setup sentence for depth 1000 gets attached to a depth-100 row. The row then
"fits", and the answer turns a correct abstention into a wrong value. The same risk applies on p09 if the
retry guesses "final". The verifier must check repaired cells without seeing the repair's reason.

**Separate from the three ideas.** The 4000-character cut in `setup_text` drops passages Find marked for the
question's columns. Picking the setup passages by column tag and distance to the value would fix p04's case with
no retry at all. It should be measured as its own variant, so that idea 1 is not credited with it.

## Idea 2: a shorter path for simple lookups

**Real call counts (ovf1, lookups):** 9-31 model calls per question. Spec 5-8, Find 4-13, columns 0-1,
Extract 1-13. Effect, best, trend and list questions: 40-129. The only stages a lookup could safely skip are the
1 ReadPaperColumns call and some Find agent steps (each subject's "other names" gap always runs). Spec and
screening cannot be skipped: they decide which rows fit. Expected saving: at most about 10 calls on a 1-paper
lookup. Latency in these runs includes waiting for a slot (3 questions at once), so per-step seconds are not a
clean measure.

**Where it would miss things.**
- "lookup" is also the type for conflict questions (p07 now, guard p17) and the fallback when a type cannot be
  organised (`spec/build.py`, around lines 169 and 277).
- Without the paper columns, rows that disagree because of an unnamed setting look like one answer (p07: P15
  tuned 0.509, untuned 0.413, P16 0.406).
- Stopping at the first verified row hides a second run or paper (p01 prints two runs' ranks).

**A routing rule code can measure.** Go short only when all of these hold:
- the type was accepted as lookup (not a fallback);
- Find kept exactly 1 paper, with no coverage gaps after Find;
- Extract gives one distinct value with every fixed cell verified.

Otherwise run the full path. In practice this saves only the paper-columns call plus agent steps, because
the check comes after Find.

**Smallest comparison.** The 10 practice and 8 guard questions, full vs short, both with a fresh cache. Count
the questions routed short, the real calls saved and the answers that changed. Likely result: 3-4 questions go
short, saving a few calls each.

**Scope.** Small. **Most likely regression:** a conflict or second-run question routed short and answered
with one value.

## Idea 3: pick the next operation from the evidence so far

**What could hold the state.**
- Spec: what the question requires (fixed cells, subjects, measure, `by`).
- Find coverage: gaps (computed, not saved).
- Rows: cells with their notes.
- links.jsonl: same, different, or unknown, with a reason.
- answer.json: `cant_tell`.

Missing: one state object, an action log with a reason per action, and a budget.

**What would have to change.**
- `run.py`: checkpointing is "one file per fixed step, later steps redo". A loop needs an action log and
  resume by replaying it. The code-hash rule still works.
- Find's agent, Extract (on a chosen set of passages) and verify must become callable one at a time.
- The Workbench (`RunPane.tsx`) draws seven fixed steps. It reads only `spec.json`, `answer.json`,
  `find.jsonl` and `rows.jsonl`, not `columns.json`, `links.jsonl` or `settings.jsonl`. It would need a timeline
  of actions. (Unrelated: its Extract table still has "group, dose, time" headers.)

**Scope:** large. Expect a new controller module, a refactor of Find and Extract into operations, new tests and
UI work.

**Questions that really need several decisions: conflicts whose cause the question does not name.** p07 and
guard p17 are examples. The path is:
1. Find every report.
2. Extract and verify them.
3. Notice that the values disagree.
4. Search each paper for the setting that differs (depth, tuning, or "this is a cited number": P16's 0.413 is
   P15's value).
5. Reread and verify that setting.
6. Compare.

Idea 1 falls short here because nothing required is missing: every row is verified, and the gap is "why do two
values differ". No missing-field check fires. Idea 2 goes the wrong way.

**Most likely regression.** "Search until something fits" picks the evidence that matches. The run path also
depends on earlier replies, so runs are harder to repeat and two variants are harder to compare. With 10
questions, path differences look like noise.

**Note.** A single code rule ("2+ fitting rows, different values, no differing cell -> one targeted setup read
per paper") covers p07 and p17 without a general controller. That is idea 1 with one more trigger, not idea 3.

## Recommendation

Test idea 1 first, cut down to routes 1 and 2 plus the "where we looked" record. It is the only idea whose
trigger code can already compute from saved artifacts, and two of the three cases are clear misses where the
evidence was found. Keep Find as the only search loop.

**Smallest experiment.** Four variants on the 10 practice + 8 guard questions:
- A = current code.
- A + setup-by-tag fix.
- A + recovery.
- A + both.

Settings: a fresh `EVQA_LM_CACHE` per variant, so calls and latency are real, and the same parallelism.

Report per variant:
- fully supported correct answers: right by the scorer, and every value in the sentence quote-anchored and
  verifier-supported;
- abstentions: right and wrong;
- real model calls;
- wall seconds per question.

**What would change this recommendation.**
- Recovery fixes nothing that the setup fix does not already fix: keep the current design plus that fix.
- Any right answer becomes wrong (watch p09 and the guard): drop route 2.

The locked 30 stay untouched until one variant is frozen. With 10 + 8 questions the result can only rule an
idea out, not prove it better.

## Research links (from memory, not re-read)

- **Sufficient Context:** models tend to answer instead of abstaining when the context is insufficient. Here, the
  "unresolved required cell" check is a sufficiency signal computed by code. Idea 1 should report it, not hide it.
- **OpenScholar:** a bounded loop of feedback and retrieving more. That is close to idea 3, but over text, not
  verified cells.
- **ALCE:** citation recall and precision. It is the model for the "fully supported" count above.
