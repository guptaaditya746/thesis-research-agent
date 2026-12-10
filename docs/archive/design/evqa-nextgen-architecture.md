# EVQA: architecture review and next-generation prototype (8 Dec 2026)

What this is: an audit of the current evqa pipeline from its code and saved runs, three alternative designs, one
of them built as a working prototype (`backend/evqa/compiler/`), and a measured comparison on 19 new questions
against the unchanged evqa and against a two-call baseline. Everything under "Measured" was run for real on
8 Dec 2026 with Claude Haiku 5.5 (`claude-haiku-5-5`, the model evqa uses). The existing pipeline was not changed.

Tags used below: **[confirmed]** = seen in code or in a saved file; **[hypothesis]** = my reading, not shown;
**[needs experiment]** = cannot be settled from what exists.

Short version, before the detail:

1. The current pipeline loses answers mostly in its own intermediate formats, not in retrieval. It never gave a
   wrong number on the new questions, but it gave a fully supported right answer on 12 of 19, at 847 model calls, and 4 answers of
   the wrong shape.
2. A two-call baseline (one answer call, one check call, arithmetic in code) got 14 of 19 at 35 calls. It is the
   bar to beat, and it is cheap.
3. The prototype (parse every table into a grid in code, let the model only point at labels, let code decide and
   compute) also got 14 of 19, at 207 calls. Its gain is not accuracy. Its gain is the kind of error: 0 wrong
   answers (the baseline: 3) and it cannot be fooled by missing rows, which the baseline is every time.
4. A slimmer variant built the same evening (one reading call instead of one per table) got 16 of 19 at 67
   calls (section 8.5). It was built after the new questions had been seen, so it is a lead, not a clean test.
5. Recommendation: **revise, do not adopt as built.** Keep the grid, the pointing and the code execution. Drop the
   per-table model calls. Retire Extract, Link, paper columns and the Find screen and marker of the old pipeline.

---

## 1. Audit of the current architecture

### 1.1 Data flow [confirmed]

`run.py:run_question` runs six steps in a fixed order, one output file each, with no way back:

| Step | Code | Reads | Writes | Model calls (my run of 8 Dec on the 19 new questions, no cache hits) |
|---|---|---|---|---|
| Spec | `spec/build.py:run`, `spec/columns.py`, `spec/prompts.py` | the question | type, subjects, measure, columns (`spec.json`) | 140 |
| Find | `find/pipeline.py:_Find.run` (`screen_papers`, `mark_papers`, `coverage`, `agent`) | all `paper.md` | per kept paper the passages marked "value" or "context" (`find.jsonl`) | 379 |
| Columns | `extract/paper_columns.py:run` | captions, first line of each table, context passages, cut at 1500 characters (`excerpt`, `PAPER_CHARS`) | extra columns found in the papers | 16 |
| Extract | `extract/core.py:run`, `read_passage`, `check`; `extract/cells.py:check_cells`, `verify` | one passage per call, plus 4000 characters of setup text (`setup_text`, `SETUP_CHARS`) | rows with one cell per column, each with a quote (`rows.jsonl`) | 294 |
| Link | `extract/links.py:run`, `by_code`, `judge` | each row's cells and the question's cells | same / different / unknown per row (`links.jsonl`) | 18 |
| Answer | `answer/core.py:run` (`lookup`, `best`), `answer/effect.py`, `answer/trend.py`, `answer/papers.py` | rows and links | the answer table and one sentence, by code | 0 |

Total 847 real calls and 5.8 million input tokens for 19 questions, 10 to 122 calls per question
(`runs/compiler/fresh/E/*/events.jsonl`). Find and Extract make 79 percent of the calls. The older run `ovf1` on the
10 practice questions shows the same shape: 451 calls, 3.2 million input tokens (my recount of its `events.jsonl`).

### 1.2 Where information enters and where it is lost [confirmed unless tagged]

- **Enters:** the question (Spec) and `paper.md` (Find). Nothing else. Gold and facts are walled off.
- **Lost at ingestion.** `find/passages.py:divide` cuts a paper into paragraphs and tables. A table is kept as one
  block of text joined to its caption. No row, column or cell is identified, so no later step can say "this number
  is in row 3, under this header". Footnotes are not attached. There is no notion of "the whole table was read".
- **Lost between Find and Extract.** Find tags passages with the columns they state (`Passage.columns`); Extract
  never reads the tag. Find's dropped papers, its coverage gaps and its agent log are thrown away
  (`find/pipeline.py:run` returns `.hits` only), so no file says where the system looked.
- **Lost by a size cap.** Extract's setup text is cut at 4000 characters in document order (`setup_text`). In run
  `fix4` this cut removed the caption that held "depth 100" for a row of question p04.
- **Lost in Extract's own check.** `extract/cells.py:check_cells` requires a cell's value to be a substring of its
  quote. When the model writes the question's words ("novice participants") for a row labelled "group novice", the
  cell is wiped to the string "not stated" and the model's value is not kept. There is no repair call.
- **Lost in Link.** A setting read from a column header carries the whole header line as its quote.
  `extract/links.py:judge` shows only the cell value and that quote, never the table, and the model answers
  "unknown" (6 of 6 such judgments in the 8 Dec evidence experiment).
- **Lost in Answer.** `Answer.not_reported` is one boolean, true whenever no row fits. "The paper is silent",
  "we found the value but threw a cell away" and "two readers disagreed" print the same sentence.

### 1.3 Which stages add information, which only reshape it

| Stage | Adds | Only reshapes or re-checks |
|---|---|---|
| Spec | the reading of the question (needed) | the fixed question type: a one-way choice (`spec/build.py:question_type`) that later steps cannot undo |
| Find screen and marker | which papers and passages matter (needed, but 167 calls for a 20-paper corpus) | the "value"/"context" roles, which Extract mostly ignores |
| Columns | settings the question did not name (useful for conflicts, p07) | in run `fix4` three extra columns restated the subject or were unrelated (`interface_condition` in p02, `relevant_count_per_query` in p09, `training_size` in p04) |
| Extract | nothing a table parser could not give for table cells; real reading work for prose | re-types numbers and quotes that are already in the source, then checks its own copy against the source |
| Cell verifier | a second opinion from the same model | re-checks a copy |
| Link | the one judgment that matters: does this label mean what the question asks | it gets the worst input of any step (a value and a quote, no table) |
| Answer | arithmetic and ordering, in code (good) | - |

The costly stages (Extract, cell verify) spend their calls on copying text that code can read exactly, and the one
semantic judgment the task needs (label against question) is made last, with the least context.

### 1.4 Semantic commitments made too early [confirmed]

- **One question type, chosen first.** "By how much ... from A to B" was typed `trend`, so the difference was never
  computed (e2). "Which systems were evaluated on X" got subject = X and listed papers, not systems (p06,
  `spec/build.py:settle`).
- **One measure string.** A test-set name folded into the measure ("nDCG@10 result on FenwickNews") made Find keep
  no paper (e4). Nothing downstream can split it again.
- **A cell must be a verbatim copy.** The schema makes the normalised meaning and the source wording one field, so
  a correct paraphrase is a check failure.

### 1.5 Deterministic and model decisions [confirmed]

| Decision | Who decides today |
|---|---|
| Passage offsets, quote anchoring, number-in-quote, unit and number parsing, ordering, differences | code |
| Question type, subjects, measure, columns | model, then code checks of the quotes |
| Which papers and passages | model (screen, marker, agent), on top of an exact-word grep |
| Row, value, cell values and quotes | model; code checks the copy |
| Cell supported or not | model (same model as the writer) |
| Label equals the question's wording | code for amounts (`links.by_code`), model for names (`judge`) |
| Is the candidate set complete | **nobody** |
| Is this an absence or a failed read | **nobody** (one string, one boolean) |

### 1.6 The specific questions of the brief

- **Can it recover a whole table with row identities, header hierarchy, caption, footnotes?** No. A table is text.
  The caption is joined since the 8 Dec caption fix; rows, columns, multi-line headers and footnotes are not
  represented. `paper_columns.excerpt` shows a table's first line only.
- **Does it tell missing, rejected, ambiguous, unresolved and unreported apart?** No (1.2, last two points).
- **Can it establish that the evidence for a comparison is sufficient?** No. `answer/core.py:best` names a winner
  when a named candidate has no value ("best of the candidates reported; not reported for X", lines 318-320) and
  when only one candidate has a value ("only one candidate reported", lines 307-309). For a "which is highest"
  question with no named candidates, the candidates are whatever rows Extract happened to produce.

---

## 2. Root causes of the known failures

Each case was traced through code and saved files by the earlier reviews of 8 Dec (`evqa-e2e-review.md`,
`evqa-evidence-experiment.md`, `evqa-retrieval-review.md`); I re-checked the code references above and re-ran the
cases through the prototype (section 8.1).

| Case | First loss [confirmed] | Root cause | Kind |
|---|---|---|---|
| p02 Tessera, novice group: false "not reported" | `cells.check_cells` wipes `participant_group` because "novice participants" is not a substring of "Tessera (group novice)" | meaning and wording share one field; a failed copy destroys a correct reading; no repair; one "not stated" state | representation |
| e3 best of two under default settings: false "not reported" | `links.judge` answers "unknown" for a cell whose quote is the full header line | the label judgment gets a quote, not the table; no cell-to-header mapping exists | representation + ingestion |
| e2 "by how much from A to B": no difference computed | Spec types it `trend` | irreversible first classification; no operation "difference between two named points along a setting" | question reading |
| e4 list: Find keeps no paper | Spec folds the test set into the measure | one free-text measure field; Find trusts it | question reading |
| p04 best of three: LanternDense "not reported", winner still named | the caption with "depth 100" was cut from the setup text (later: caption fix); `best` names a winner with a candidate missing | size cap in document order; no sufficiency rule | information loss + execution |
| p06 "which systems on HarborQA": lists papers | `settle` makes the test set the subject | subject / setting chosen by a code rule over model spans | question reading |
| p09 near miss: right "not reported" for a weak reason | P20 never becomes a candidate ("Marlow Lab" does not match "marlow-bestrun-1") | exact-phrase search; Find's misses are not recorded | retrieval |
| cost: 9 to 129 calls per question | one Extract call per marked passage, context passages included | extraction by copying | architecture |

Pattern: five of the eight are caused by the intermediate representation (text passages, verbatim cells, one
type, one measure string). Only p09 is a retrieval failure. None is a wrong number: the code checks hold. The
system fails by saying "not reported" for things the papers state. **[hypothesis]** More validators or repair
calls would fix single rows of this table and add calls; they would not give the system a table, a candidate set
or a second state for "nothing".

---

## 3. Three alternatives

### A. Minimal evidence-grounded answerer

Retrieval by word overlap (no model), the best regions as text, **one** answer call that returns claims (subject,
measure, settings, value, quote) and an operation, **one** blind check call, then code: quote anchoring,
number-in-quote, arithmetic, ranking. Exists as `experiments/evidence-bundles/baseline.py`; run here unchanged.

- Disappears: Spec, Find screen/marker/agent, Columns, Extract, cell verifier, Link.
- Remains: passages with offsets, anchoring, code arithmetic.
- New abstractions: none.
- Information loss: little, the model sees whole tables with captions in one context.
- Fixes: p02, e2, e3, e4-with-evidence, cost (2 calls).
- New failures: the candidate set is whatever the model claims; "not reported" is the model's word, unchecked;
  a row missing from the evidence cannot be noticed; operations outside its fixed list (runner-up, "which
  setting") come out in the wrong shape.
- Complexity: about 300 lines. Calls: 2. Latency: 5 to 12 seconds.
- How to show its value: it is the baseline every richer design must beat on fully supported answers per call.

### B. Evidence compiler and execution engine

Question to a small revisable specification (needs, options, operation); retrieval finds source **regions**, not
facts; evidence is kept as canonical records whose value and place come from the source and whose meaning is
judged separately; code checks each operation's evidence obligations and computes the answer.

- Disappears: Columns, Extract, cell verifier, Link, the question type, the "not stated" string, Find's screen and
  marker.
- Remains: offsets, arithmetic in code, the seed wall, the call cache.
- New abstractions: source grid, need / option, evidence record, obligation, scope.
- Information loss prevented by: reading tables in code; never copying a value; keeping raw labels beside the
  judged meaning; keeping five states of "nothing".
- Fixes: all eight rows of section 2 in principle; sufficiency for rankings and lists.
- New failures: a wrong label judgment now silently excludes a candidate; two readings can disagree and block an
  answer; a split of the question into needs can be wrong; prose-only facts still need a reading model.
- Complexity: about 2200 lines as built, prompts included. Calls: 6 to 24 as built. Latency: 20 to 90 seconds.
- How to show its value: questions over a candidate set, with rows or regions withheld from the evidence.

### C. Corpus fact base built once (schema-on-write)

A materially different trade: read every paper **once, without a question**, into a table of result records
(grid cells by code, prose numbers by one model pass per paper with a blind check), with raw labels kept. A
question then needs only a selection over that table (one call that picks rows by their labels) and code.

- Disappears: all per-question reading of papers; retrieval as a step (the table is small enough to filter).
- Remains: offsets, code arithmetic, the label judgment.
- New abstractions: the fact base and its build log; a selection.
- Information loss prevented by: reading everything once, so the candidate set for any ranking or list is the
  whole corpus by construction, and an absence claim is a query that returns nothing.
- Fixes: sufficiency and absence most directly; cost per question (1 to 2 calls).
- New failures: the build has no question to tell it what matters, so prose facts stated in unusual ways are
  missed for every later question; a build error is repeated in every answer; papers change, the base goes stale;
  questions that need text (why, how) get nothing from it.
- Complexity: medium for these papers (about 11 result tables), high for real papers with figures and nested
  tables. Calls: about 60 once per paper for prose, then 1 to 2 per question.
- How to show its value: list and "highest across all papers" questions, and the build's recall against the fact
  table (`data/seed/webis/facts.jsonl` has 46 facts with spans, so recall is measurable by code).

Not built. The prototype's grid is the code half of C; C's model half (one pass over all prose) is the open risk.

### Side by side (expected, before measuring)

| | evqa today | A minimal | B compiler | C fact base |
|---|---|---|---|---|
| Model calls per question | 9-129 | 2 | 6-24 | 1-2 (after the build) |
| Candidate set comes from | extracted rows | the model's claims | the source grid | the whole corpus |
| Can notice a missing row | no | no | yes | yes |
| Paraphrased label | fails the copy check | fine | judged, raw kept | judged, raw kept |
| States of "nothing" | 1 | 2 | 5 | 2-3 |
| Works on prose-only facts | yes (slowly) | yes | yes (weaker) | only if the build caught them |
| Descriptive questions | no | partly | hands over to A | no |

---

## 4. Recommendation

Built and measured: B. Recommended after measuring: **B's core with A's economy**, that is:

- **Keep** from B: the source grid (`compiler/source.py`), records whose value and place come from the grid
  (`compiler/bind.py:Record`), the status rules, the operations with obligations (`compiler/execute.py`), the five
  kinds of "nothing".
- **Change**: one reading call for the question and all candidate regions together (as A does, and as
  `compiler/lite.py` tries), a check call only for the regions that matter, search rounds only for a named
  open obligation.
- **Remove from the current system**: `extract/` (core, cells, links, paper_columns, prompt), the question type in
  `spec/`, the screen, marker and agent of `find/pipeline.py`, the "not stated" string and the `not_reported`
  boolean, `answer/core.py:best`'s winner with missing candidates. Keep `find/search.py`, `norm.py`, `lm.py`, the
  contracts for runs and events, the seed wall and its tests, and the Workbench (it would show records and
  obligations instead of rows and links).
- **Keep A as a permanent arm** of every evaluation, and as the route for descriptive questions.
- **Do C's code half now** (it is `source.py`), and test C's model half as its own experiment before relying on it.

Why not B as built: section 8 shows it does not beat A on fully supported answers and costs six times the calls.
Why not A alone: section 8.3 shows it is wrong every time a row is missing and says so with full confidence.

---

## 5. Data flow and core abstractions of the prototype

```
paper.md --(code, once)--> source grid: tables (caption, headers, row labels, cells), paragraphs (numbers)
question --(1 call)------> Spec: needs [measure | thing | condition], options, operation, direction, position
Spec + grid --(code)-----> ranked regions (weighted word overlap)                         locate.py
region + Spec --(1 call)-> label judgments by id: same | different, with the label's own words   bind.py
same pairs --(1 blind call)-> second reading: same | different | silent                   bind.py
disagreements --(1 call, only if any)-> referee, must copy the words                      bind.py
code --------------------> evidence records (value, unit, offsets from the grid; status per need)
code --------------------> operation with obligations -> answer, or which obligation is open     execute.py
open obligation ---------> the next search (that option, that need, that scope)           pipeline.py
```

| Abstraction | Where | What it holds |
|---|---|---|
| Part, Value, Table, Text | `source.py` | raw text with exact offsets; a cell's number, spread, unit, bold mark; empty and unreadable cells; `regular` (every row has the header's width) |
| Need, Spec | `spec.py` | separate requirements with a role, the question's own words as a quote, options, operation; `history` of replaced readings; `left_out` for the part no operation covers |
| Record | `bind.py` | one number: raw (from the grid), stable place (offsets, `P15/T2:r4,c3`), raw labels (caption, column, row), the judged status per need, both readings, the words pointed at, `name` of the varying thing, gap fields, `basis` for a derived value |
| Status | `bind.py` | same, different, silent, disputed. A label's raw text and its meaning are separate: "group novice" stays raw, "same as novice participants" is the judgment |
| Scope | `execute.py` | regions read, paragraphs screened out, regions of the absence scope not read, irregular tables, unreadable cells, needs whose words occur nowhere |
| Obligation | `execute.py` | what an operation needs, and its state: resolved, missing, not_stated, disputed, ambiguous, gap_only, rejected, unreported |
| Result | `execute.py` | status (answered, several, qualified, tie, not_established, not_reported, not_found), the records used, the records considered, the closest misses, one sentence written by code |

Obligations per operation (enforced in code, no model call after them):

| Operation | Runs only when |
|---|---|
| lookup | one distinct confirmed value; several are all shown, none picked |
| difference | each of the two options has exactly one confirmed value, same unit; different regions give "qualified" |
| best of named | every option has a confirmed value, and the winner beats every value a rival could still have |
| argmax, runner-up | candidates are every filled cell of the read regions not ruled out; no unconfirmed candidate could reach the asked position; every contributing table regular and readable; enough candidates |
| list | confirmed names; unconfirmed ones shown apart as "possible" |
| absence | nothing confirmed, nothing open, and every region that mentions the measure and the item was read or screened |

Spec revision: when a binder reports that a need joins two things and nothing was confirmed, the question is read
once more with that remark (`spec.revise`, used on p10 in development). Escape route: operation `describe` returns
status `freeform`; the caller sends such questions to A.

---

## 6. Verification: what code does, what a model does, what nobody can do yet

| Check | In the prototype | Why |
|---|---|---|
| Source anchoring | code, by construction: a value is a grid cell or a numbered token, never retyped | nothing to verify; the old "value not copied from quote" failure cannot happen |
| Number, spread, unit, bold mark | code (`source.py:_cell_value`) | parsing |
| Which row and column a number belongs to | code (the grid) | "right number, wrong system" cannot happen for a table cell |
| Does this label mean this need | model, twice, blind; a third reading only on disagreement; the words must be in the label | semantic; the one judgment that needs a model |
| Measurement compatibility | code for units printed with the number; the rest (same test set, same setup) only through the needs | units not printed with the number are **not** checked (open) |
| Evidence sufficiency | code (`execute.py`, obligations) | a rule, not a feeling |
| Arithmetic, ordering, ties | code | - |
| Final answer support | no check needed: the sentence is assembled by code from executed records | rendering cannot add a fact |

What the measurements say about the model checks:

- **The second reading is not independent.** Same model, similar prompt. Two errors on the new questions passed
  both readings: in f12 both took rank numbers (5, 9, 23) for nDCG@10 values because the paragraph mentions the
  measure; in f08 both judged "marlow-bestrun-1" to be "Marlow-run1". The referee was needed once in 19 questions.
  So the second reading mostly agrees; it caught reading slips in development (the caption with "depth 100" in
  p04) but not shared misreadings. **[needs experiment]** a different model as checker.
- **A blind checker needs the table's shape.** Given a bare label, Haiku called the column "Wikipedia" a
  *different* interface from "Tessera" (development run 2). Showing the header that stands above the row labels
  fixed it. Blind should mean "does not see the first verdict", not "sees less of the source".
- **A wrong exclusion is silent.** If both readings call a row "different", it leaves the candidate set and no
  rule notices. This did not happen on the measured questions; nothing rules it out.

---

## 7. Evaluation design

Set: 19 new questions (`experiments/compiler-eval/questions.py`), written before any system ran on them, gold made
by code from the fact table and frozen with a hash (`runs/compiler/fresh/gold.sha256`). The prototype's prompts
were developed on the 10 practice questions and the 5 questions of the earlier evidence experiment only (3 runs,
kept in `runs/compiler/dev1` to `dev3`).

Each gold fact carries the character span of its number in `paper.md`, so support is checked by offsets, not by
reading the answer text (`experiments/compiler-eval/score.py`):

| Failure type | How it is separated |
|---|---|
| Retrieval | recall: gold candidate facts whose number lies in a region the system read |
| Source parsing | `source.check` on all 20 papers (0 failures, 25 of 25 tables regular) and unit tests |
| Extraction | for the prototype not applicable (no value is retyped); for A and evqa: the cited span must hold the gold number |
| Semantic interpretation | the prototype's trace holds both readings per label; failures show as disputed or as a wrong record class |
| Candidate coverage | "sufficient": every gold candidate fact is among the spans the system considered |
| Operation selection | the answer has the wrong shape (a list where a winner was asked) |
| Computation | unit tests (differences, ties, units, positions) |
| Unsupported answer | answered without qualification, and wrong or right without evidence or coverage |
| Unnecessary abstention | the gold has an answer and the system gave none |

Outcome per question: **FSC** (fully supported correct; a right abstention counts), right but unsupported, wrong,
abstained. A right winner read off the wrong number is "right but unsupported", not FSC (this caught f12).

Conditions from the brief and where they are covered:

| Condition | Covered by |
|---|---|
| Omitted true winner, omitted lower candidate | controlled evidence, section 8.3 |
| Right number, wrong system | f04 (neighbouring column is another measure); structurally excluded for cells |
| Default against tuned, conflicting conditions | f02, f06, f13, f16 |
| Missing endpoint | f19; unit test |
| Paraphrased label with a correct anchor | f02 ("out-of-the-box"), f01, p02 |
| Test-set name folded into the measure | e4 (development) |
| Difference, not trend | f06, f07, f08, e2 |
| Legitimately unreported | f17, f18, f19 |
| Ties, incompatible units | unit tests only: the corpus has neither |
| Ambiguous table headers | **not covered**: the made-up papers have none |

---

## 8. Measured results

All runs: 8 Dec 2026, Haiku 5.5, one run per cell, no repeats. Calls are real model calls; "replays" are
cache hits of identical prompts and are not counted as calls.

### 8.1 Development set (15 questions, used to build the prototype; judged by me, not a test)

| | Right | Notes |
|---|---|---|
| evqa (earlier runs) | 8 of 10 practice (`fix4`, thesis-scorer), 2 of 5 evidence-experiment questions | p02, p06, e2, e3, e4 wrong |
| A minimal (earlier run) | 4 of 5 evidence-experiment questions | never run on practice |
| B compiler, run 3 | 12 clearly right, 3 partly: p01 gives both runs' ranks (5 and 9), p03 gives the difference and says the significance part is not addressed, p06 lists six systems with one name repeated | 152 calls, 10.1 per question |

The six cases of section 2 that the prototype was aimed at (p02, e2, e3, e4, p04, p09) all came out right or as a
correctly reasoned abstention in run 3. p04 is the clearest: all three candidates confirmed, ForgeT5's value worked
out from "QuillRank scores higher than ForgeT5 by 0.140", LanternDense's taken from the table whose caption holds
the depth. Run 1 and 2 failed several of them; what changed between runs is listed in 9.1.

### 8.2 New questions, each system on its own retrieval (19 questions)

| | evqa (unchanged) | A minimal | B compiler (first run) | L compiler-lite (built after, see 8.5) |
|---|---|---|---|---|
| Fully supported correct | 12 | 14 | 14 | 16 |
| Right but unsupported | 1 | 2 | 2 | 1 |
| Wrong | 4 | 3 | **0** | 1 |
| Abstained though the gold has an answer | 2 | 0 | 3 | 1 |
| Unsupported claims (no qualification given) | 5 | 5 | 2 | 0 |
| Retrieval recall (gold candidate facts in read regions) | 44/46 | 43/46 | 45/46 | 43/46 |
| Model calls, total (per question) | 847 (44.6) | 35 (1.8) | 207 (10.9) | 67 (3.5), plus 15 replays |
| Tokens in / out | 5.82M / 448k | 244k / 18k | 1.21M / 201k | 443k / 177k |
| Seconds, median per question | 169 * | 7.1 | 36.5 | 39.9 * |

\* measured while other runs shared the six call slots; A and B were measured alone. Use calls and tokens to
compare cost.

Per question (FSC = fully supported correct, U = right but unsupported, W = wrong, A = abstained, +q = the system
itself said the result is limited):

| Q | asks | evqa | A | B | L |
|---|---|---|---|---|---|
| f01-f06 | lookups, one difference | 5 FSC, f02 A | 6 FSC | 6 FSC | 6 FSC |
| f07 | difference between two rows | FSC | FSC | A | FSC |
| f08 | gap between two runs | A | FSC | A | FSC |
| f09 | best of two named | FSC | FSC | FSC | FSC |
| f10 | which training size is best | FSC | W | FSC | FSC |
| f11 | highest across the papers | W | U | FSC | U +q |
| f12 | runner-up | W | W | U | FSC +q |
| f13 | best under default tuning | W | FSC | A | A |
| f14 | list of groups | W | FSC | FSC | FSC +q |
| f15 | list of systems (one only as a gap in prose) | FSC | W | FSC | W +q |
| f16 | several values under different conditions | U | U | U | FSC |
| f17-f19 | not reported | 3 FSC | 3 FSC | 3 FSC | 3 FSC |

What the differences are made of [confirmed from the saved outputs]:

- **evqa** fails the same way as before: false "not reported" (f02: the paraphrase "out-of-the-box" against a
  header cell; f08) and the wrong answer shape for questions over a candidate set (f11 printed 12 values instead
  of a winner, f12 and f14 printed lists of subjects or papers, f13 printed two values). No wrong number.
- **A** is right wherever one table and one reading settle it. It fails on candidate sets: f10 names the system
  instead of the size (its claim schema has one "subject"), f12 has no runner-up operation, f15 misses the member
  stated only as a gap, f11 is right without having seen every candidate.
- **B** gave no wrong answer. Its three abstentions: f07, the question call wrote the two end points both as
  options and as conditions, so no row could fit (a rule the prompt states and code did not check; after adding
  that check, `B2-after-spec-check`, f07 is right: 15 of 19, the other 18 answers unchanged from cache); f08, both
  readings took "marlow-bestrun-1" for "Marlow-run1", so the run had two values; f13, a higher value in another
  paper (0.587) has no tuning stated, so B refuses to name the winner. The gold says the winner is LanternDense;
  B's refusal is the sufficiency rule working as designed and costing an answer.
- **B's f12** is the instructive failure: the right name for the wrong reason (rank numbers read as scores, agreed
  by both readings). The scorer does not give it full credit.

Paired, B against A: B better on f10, f11, f12, f15 (all candidate-set questions); A better on f07, f08, f13.
With 19 questions and one run, 14 against 14 (or 16) is not a difference in accuracy. The difference in *kind* of
error is consistent: 3 to 4 wrong answers for A and evqa, 0 to 1 for the grid-based systems.

A on B's regions (`A-same`, equal evidence): 14 FSC, 4 wrong. More evidence did not help A; one answer flipped
to wrong (f16).

### 8.3 Controlled evidence: rows or regions withheld (8 questions with two or more gold candidates in tables)

Evidence is fixed by code from the gold spans; only the answering mechanism differs. "B, rows only" is the same
prototype told to use only the rows it was shown: an ablation that imitates building evidence from retrieved text.

| Evidence given | A minimal | B, rows only (ablation) | B, reads the source table |
|---|---|---|---|
| The gold tables, whole | 3 FSC, 2 U, 3 W | - | 5 FSC, 2 U, 1 W |
| Same, the winner's row cut out | 0 right, 6 W, 2 A | 0 right, 7 W, 1 A | unchanged: 5 FSC, 2 U, 1 W |
| Same, the lowest candidate's row cut out | 0 FSC, 2 U, 5 W, 1 A | 0 FSC, 4 U, 3 W, 1 A | unchanged |
| The winner's whole table withheld (4 questions) | 4 W, none flagged | - | 4 W, 3 of them flagged "holds only for the sources read" |

Reading it honestly:

- The first three rows show the mechanism, not a surprise: a system that takes its candidates from the source
  cannot be hurt by a cut in the evidence text, and the same code without that property is as wrong as A. This is
  the brief's "A 91.2, B 89.7, C 93.4 missing" case. With the winner's row missing, A gave a wrong answer 6 times
  out of 8 (and abstained twice), each time with valid quotes and correct arithmetic.
- The last row is the limit. If a whole table is never found, no design can know its content. B can only say
  that regions mentioning the measure were left unread, and did so in 3 of 4; the fourth (f16, a lookup that
  returns several values) has no such flag. That is a gap in `execute.py:_lookup`.
- B's wrong answer on whole tables (f15) and its two "unsupported" (f11, f16) are cases where one gold candidate
  exists only in prose and this condition gives tables only, while the harness declares the tables to be the
  whole scope. In 8.2, where B searches itself, f11 and f15 are fully supported.

### 8.4 Cost of the prototype

207 calls on 19 questions: 19 question calls, 103 bind calls, 68 check calls, 16 screen calls, 1 referee call.
A third of the regions it bound (35 of 106) turned out irrelevant. The three "not reported" answers cost 15 to 22
calls each, because the absence scope (every table and paragraph that mentions the measure and the item) is read
before the claim is made. That is the price of a bounded absence; A says "not reported" in one call, unchecked,
and was right all three times here.

### 8.5 Compiler-lite (`backend/evqa/compiler/lite.py`), built after seeing 8.2

One reading call receives the question and the best 4 tables and 6 paragraphs (A's own retrieval) as grids with
ids, and returns the reading of the question and the label judgments together. Then the same check, referee,
status rules and execution. No search rounds, no screen, no sweep.

Measured: 16 of 19 fully supported, 1 wrong (flagged), 1 abstention, 0 unqualified unsupported claims, 67 calls
(3.5 per question). On the development set: 53 calls for 15 questions.

Why this is a lead and not a result: it was designed after the 19 questions had been run and read, so they are
no longer unseen for it; 15 of its 82 requests were cache replays of the prototype's check calls; one run. It does show that the per-table calls were
not what made the prototype reliable, and that a candidate set left open is reported as "holds for the sources
read" (4 answers) rather than claimed. Its absences are "not found in the sources read", never "not reported".

---

## 9. Blockers, failure modes, open assumptions

### 9.1 What had to change during development (3 runs on the 15 development questions)

| Seen | Change |
|---|---|
| Run 1: the blind checker called a column of another kind "different" from the item, so the Tessera row stayed disputed | the checker now sees the table without numbers, and the header above the row labels |
| Run 2: "does X change Y", "how long", "do the papers agree" were read as needing no number | the question prompt narrows "describe" and adds `left_out` |
| Run 2: one reader missed a condition in a caption (p04) | a third reading for disagreements only, which must copy the words |
| Run 2: values of other measures shown as "closest" (p10) | a record is a candidate only if its source states the measure and the item |
| Run 2: a list was called complete after 4 tables (p06) | a list question may have no measure; the absence scope then uses every need |

Prompt versions are recorded in each output file (`prompts`); the earlier outputs are kept.

### 9.2 Failure modes observed [confirmed]

1. A shared misreading passes both readings (f08 entity, f12 rank against score).
2. The question call can break its own rules (f07); every rule in a prompt needs a code check.
3. The sufficiency rule refuses answers a careful person would give (f13). Whether "0.587, tuning not stated" may
   be ignored is a policy choice the system cannot make; today it abstains.
4. Names of the varying thing are not normalised: "QuillRank" and "QuillRank (training queries 1000)" count as
   two list items (p06).
5. A lookup with several values is not marked as limited when regions were left unread (8.3).
6. "Closest values" after an absence can be poorly chosen (f17 shows other systems' values).
7. Cost: 11 calls and 36 seconds per question for the full loop.

### 9.3 Not built

- Attaching a condition stated elsewhere in the paper (a setup table, "unless stated otherwise") to a table's
  numbers. Today such a condition stays "not stated". This is the riskiest missing piece: done wrongly it turns a
  right abstention into a wrong value.
- A hard source scope ("in Table 3 of the overview paper"): the scope words only steer retrieval.
- Figures, multi-page or nested tables, footnote marks, units given only in a header ("(ms)").
- The free-text route itself: `describe` questions return status `freeform` and are meant to go to A.
- The Workbench view of records and obligations.

### 9.4 Assumptions that the data cannot test

- **Tiny regular tables.** The made-up papers have 11 result tables of at most 4 rows, all regular. On real
  papers the parser will meet tables it cannot read; then `regular` is false and rankings are refused. How often
  is unknown. This is the largest threat to the whole direction. **[needs experiment]** on the real Webis papers.
- **Word-overlap retrieval** found 45 of 46 gold facts here because the questions use the papers' names. A
  paraphrased measure ("usability score" for SUS) would find nothing; the code then says so
  (`Scope.unlocated`), but does not recover.
- **One model.** Reader, checker and referee are the same Haiku.
- **One run per cell, 19 questions, written by the person who built the prototype.** Enough to rule ideas out,
  not to rank 14 against 16.
- **The scorer and the gold filters are mine.** Gold comes from the fact table by code, but the choice of which
  facts form a candidate set (f13: only rows with tuning stated) decides who is "right".

---

## 10. Continue, revise or abandon

**Revise.**

- **Abandon** the full loop as built (`pipeline.py` with per-table bind calls, search rounds and sweep) as the
  default path. It is not more accurate than two calls and costs six times as much. Keep its sweep as an optional
  step for one purpose: turning "not found" into a bounded "not reported" when the user asks for that certainty.
- **Continue** with the parts whose value was measured: the source grid, pointing instead of copying, code
  execution with obligations, separate states for "nothing". They removed wrong answers (3-4 down to 0-1) and
  made the missing-row failure impossible, and they are what makes the lite variant work at 3.5 calls.
- **Replace** evqa's Extract, Link, paper columns and question type with them. On the new questions the old
  pipeline was the least accurate (12 of 19), the most expensive (847 calls) and wrong 4 times in the shape of
  its answer.
- **Keep A** in every comparison. Any future gain must be shown against it at equal evidence.

Next three experiments, in order, each small:

1. A clean test of the lite variant: about 20 further questions written by someone else, frozen first, three
   runs per system, A and lite on the same regions. Decide by fully supported correct and by wrong answers.
2. The grid on real papers: run `source.py` over the real Webis papers, count irregular tables and unreadable
   cells by hand on a sample of 30 tables. If more than about a third fail, the direction needs a table model
   first and this plan changes.
3. A different model as the blind checker on the two shared misreadings (f08, f12) and on 20 label pairs with
   known answers, to see whether independence buys anything.

---

## Reproduce

```
cd backend
export EVQA_LM_CACHE=$PWD/../runs/compiler/llm-cache.jsonl EVQA_MAX_CALLS=6
python ../experiments/compiler-eval/questions.py                       # questions + gold (hash in gold.sha256)
uv run python ../experiments/compiler-eval/arms.py compiler fresh      # B
uv run python ../experiments/compiler-eval/arms.py minimal fresh own   # A
uv run python ../experiments/compiler-eval/arms.py minimal fresh same  # A on B's regions
uv run python ../experiments/compiler-eval/arms.py lite fresh          # L
uv run python ../experiments/compiler-eval/arms.py evqa fresh          # existing evqa, unchanged
uv run python ../experiments/compiler-eval/arms.py adversarial fresh   # rows / regions withheld
uv run python ../experiments/compiler-eval/score.py fresh              # scores.json, scores.md
uv run pytest evqa/tests/test_compiler.py                              # 14 code-only tests
uv run python -m evqa.compiler --questions-file Q.jsonl --out DIR      # the prototype on any {qid, question} file
```

With the saved cache the commands replay the recorded calls; with a new cache file they call the model again and
the numbers may differ. Outputs: `runs/compiler/fresh/{B,A-own,A-same,L,E,adversarial}/`, per question the
reading, every record with both readings, the obligations, the search steps and the cost.

Files: `backend/evqa/compiler/` (`source.py` grid, `spec.py` question reading, `locate.py` region search, `bind.py`
label judgments and records, `execute.py` operations, `pipeline.py` loop, `lite.py` one-call variant, `calls.py`
metering), `backend/evqa/tests/test_compiler.py`, `experiments/compiler-eval/` (`questions.py`, `arms.py`,
`score.py`). Nothing in the existing pipeline was edited. Adding the package changes evqa's code hash, so resuming
an old run folder needs `EVQA_ALLOW_CODE_CHANGE=1` (as with `directed/`).

Not mine and left alone: the working tree had an uncommitted change to `backend/evqa/directed/loop.py` before
this work started. It removes that prototype's subject check and its "unresolved" answer for incomplete
comparisons.
