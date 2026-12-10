# evqa as a research agent over structurally read papers: design, prototype, measured results (8 Dec 2026)

Follow-up to `evqa-nextgen-architecture.md` (same day, earlier). That report ended with "revise": keep the table
grid and the code maths, drop the per-table model calls. This one builds the revised system, grows the corpus from
20 to 100 papers with much harder tables, and measures everything again.

Every claim carries one of four labels: **[code]** confirmed by reading or running code, **[experiment]** confirmed
by a run whose files are named, **[hypothesis]**, **[open]** needs more work.

## Short version

1. **The corpus was the weak point of the first report, and it is fixed.** 80 new papers (P21-P100) with two-level
   headers, HTML tables with merged cells, row groups, rank beside score, mean ± spread, intervals, footnote marks,
   continued tables and rows damaged on purpose. Code makes every number and every table; Haiku only writes prose
   around number tokens. Answer key by code, 34 question families.
2. **The old table grid does not survive these tables; the new reader does.** Of 4,236 table numbers the old grid
   (`evqa.compiler.source`) represents 1,525 correctly, flags 968 and silently misrepresents 1,743. The new reader
   (`evqa.research.structure`) has 4,236 right, flags the 16 cells in damaged rows, and 0 silent errors. Caveat: I
   wrote both the generator and the reader.
3. **The new system (N) is a small toolkit plus a bounded agent plus an execution engine.** One model call per
   turn, 2.7 calls per question on average. On 68 held-out questions: RESULT_LINE_N.
4. **The agent matters more than the execution engine for accuracy.** The same agent with a free-text answer (F)
   scores the same as N. One-call variants lose 12-17 questions. What execution adds is not accuracy but an answer
   you can audit: the full candidate list is shown in RESULT_POOL rankings (F: RESULT_POOL_F), no number is copied,
   and a refused computation cannot be talked into an answer.
5. **Recommendation: revise, then adopt as the main line.** Adopt the reader, the toolkit and the agent loop now.
   Keep the execution engine, but it still has holes that only the old 19 questions exposed (rankings across many
   papers). Compiler-lite and the old pipeline should not be developed further.

## 1. What was asked, what was decided

The brief asked for an embedding-free research agent over structurally processed real papers. Two decisions by
Aditya on 8 Dec changed the plan:

- **Synthetic only.** evqa is built and judged on made-up papers, because only they have an answer key made by code.
  No PDF parser was installed; the 100 real Webis PDFs stay style references. So "structural processing" here means
  reading Markdown with pipe tables and HTML tables, and "the original" is `paper.md`.
- **Grow the corpus to 100 papers with Haiku, and improve the paper generator on the way.**

What that means for the brief's "real paper" points: the structural challenge set is built into the generator
(every feature listed in the brief except multi-page layout and figures with readable content), and correctness is
measured against the generator's truth grid, which is independent of any reader. What it cannot show: how a PDF
converter damages tables. The "damaged on purpose" rows are a small stand-in. **[open]**

Constraints kept: no embeddings, no vector index, no learned retrieval (search is BM25 and exact text,
`research/index.py`); preprocessing is structural only (`research/structure.py` reads no meaning and calls no
model); nothing learned at question time is stored for later questions. **[code]**

## 2. What the first report got right and wrong

| Claim of the first report | Now |
|---|---|
| Old evqa loses evidence in its middle steps and costs about 45 calls per question | Unchanged. **[experiment, first report]** Re-run on the new corpus: RESULT_E |
| "Structure-preserving grid + pointing + code maths is the part worth keeping" | Pointing and code maths: yes. The grid itself: no. It assumes the first column is the row label, one header line, no HTML. On the new corpus it silently misrepresents 41% of the table numbers. **[experiment]** `runs/research/audit/audit.json` |
| Compiler-lite (one reading call) scored 16 of 19, "a lead, not proof" | It was not proof. On the new corpus: 8 of 32 dev questions, RESULT_L on held-out; it also crashed on tables with uneven rows (`bind.py:356`). **[experiment]** |
| "Search rounds add little; one reading call is enough" | Wrong once the corpus has 100 papers and conditions live in other sections. One-call variants of the new system lose 12-17 of 68 questions against the multi-turn agent. **[experiment]** |
| Blind second reading plus referee catches wrong label judgments | Dropped without loss. The new design prevents the same errors by what the interface allows, not by reading twice. Whether a targeted checker would still help was not tested. **[open]** |
| The minimal two-call answerer is a strong, cheap baseline | On easy tables, yes. Here: RESULT_A. It abstains a lot (its retrieval hands it raw HTML or the wrong region) and is wrong about as often as before. **[experiment]** |
| A question spec with a fixed operation is needed up front | Not needed. In the new system the operation is chosen at the moment of computing and can be changed on any turn. **[code]** |
| "19 questions on tiny tables" is the main caveat | Correct, and it mattered more than the report guessed. |

The first report's numbers stay as they were (`runs/compiler/fresh/scores-8dec-first-report.*`).

## 3. The grown corpus and the improved paper generator

`services/paper-factory/src/paperfactory/grow/` (new, with tests). **[code]**

- `world.py`: 16 research lines x 5 papers (2 method papers, 1 reproducibility study, 1 shared-task notebook, 1
  resource paper or user study). One value per (system, test set, measure, setting); a re-run in another paper is
  its own key, which is how planned disagreements are made. 4,668 facts, 280 tables, 40 figures.
- `render.py`: a truth grid becomes a pipe table, an HTML table with spans, or a pipe table whose second header
  level sits in the first body line. Every printed number's position is recorded.
- `write.py`: Haiku writes sections around tokens (`{F12}` a number, `[[T2]]` a table). It may not type a digit.
  Code checks every section (tokens once, names kept, no typed digit), asks for one repair, rewrites a failing
  section alone, and falls back to plain sentences. Result: 80 papers, 317 calls, 0 fallback sections, 0 unplaced
  numbers, about 8 minutes. **[experiment]** `data/seed/webis100/grow-report.json`
- `questions.py`: 34 families with gold by code (lookups in tables and prose, differences, named comparisons,
  rankings with conditions, lists, cross-table, cross-paper, conditions by footnote, label or column,
  near-duplicate run names, abbreviations defined in text, rank beside score, spread and interval parts, row
  groups, explicit table scope, incompatible measures, figure-only values, absent entities, damaged rows,
  descriptive questions). Research lines 0-3 give the 32 dev questions, lines 4-15 the 68 held-out ones.

What the old generator could not do and this one does: tables beyond one header line; conditions that live in a
footnote, a caption or the setup section; planned "nothing" cases (figure only, other measure only); exact
positions without a tagging step; no model gateway needed.

**A defect it still has [experiment]:** the writer adds sentences nobody planned. Four method papers were meant to
say nothing about the baselines' parameters. In two of them (P27, P67) Haiku wrote "all methods are run with
default parameters". That makes the gold of two questions (d09, h17) wrong. Found from system answers, confirmed
by reading the papers. The generator needs a check for additions (a blind reader per paragraph, as paper-builder
planned). Until then, questions whose gold depends on the paper being silent are not safe.

## 4. Structural audit

`experiments/research-eval/audit.py`, output `runs/research/audit/audit.json`. For each of the 4,252 numbers
printed in a table: does the reader have a cell at that exact place with the right value, header path, row label,
row group, footnote marks and table number? **[experiment]**

| Reader | correct | flagged (reader says it cannot vouch) | silently wrong |
|---|---|---|---|
| new: `research/structure.py` | 4,236 | 16 (all in rows damaged on purpose) | 0 |
| old: `compiler/source.py` | 1,525 | 984 | 1,743 |

Where the old grid goes silently wrong: the row label is not the first column (leaderboards: 1,052 numbers), a
second header level (507), row groups (360), continued tables (352), mean ± spread cells (344). HTML tables it
does not read as tables at all (776, flagged).

What the new reader does about each hard case, and says in `table.flags`: header group names carried to the
right ("header-filled"), group lines ("group-lines"), cells spanning rows, continued blocks joined into one table,
notes linked to marks, rows with the wrong number of cells kept raw and marked broken (never shifted), cells that
start like a number but are not a known shape marked unread (never guessed).

Limits of this audit: the reader was written by the person who wrote the generator, for these layouts; a first
version of the reader left continued blocks as separate unnamed tables and the audit did not notice until a unit
test did (the audit now checks the table number). Layouts the generator does not make are untested: multi-row
cells in the middle of a table, nested tables, tables split across pages by a converter, footnotes far from the
table. **[open]**

## 5. The architecture

```
paper.md --(code, once)--> objects with ids and exact places        research/structure.py
                              |
                 word index (BM25 + exact text)                       research/index.py
                              |
   question --> start context made by code --> model turn --> tool calls --> results --> next turn ...
                                                   |                                      research/agent.py
                                  search / find / outline / read / raw                    research/tools.py
                                  compute (pointing at ids) --> checks --> result         research/execute.py
                                                   |
                                   answer = a successful computation | a bounded "nothing" | quoted sentences
```

### 5.1 Structural representation and provenance **[code]**

Objects: paper, section (`P22/s4.3`), paragraph (`P22/p14`), table (`P22/T2`, the printed number), row, column,
cell (`P22/T2/r8c2`), note (`P22/T2/n1`), figure (`P22/G1`), reference, number in a paragraph (`P22/p14#2`).
Every object has start and end offsets into `paper.md`; `check(doc)` proves that each part's text is exactly the
file's text at that place. A cell keeps its raw text, the number with its own offsets, spread, interval, unit,
marks and bold. A row keeps all its text cells: nothing decides which one is "the label". Paragraphs know which
tables and figures they name. The reader never asks what a value means.

### 5.2 Toolkit **[code]**

Five looking tools, each returning source content with ids: `search` (BM25; optional paper and kind), `find`
(exact text; with a list: the objects holding all terms), `outline` (one paper's sections, tables, figures),
`read` (any object in full; a table comes with header paths, groups, notes, flags and "mentioned in"), `raw` (the
untouched text). A search hit is a pointer; the rule and, in execution mode, a code check make the model read the
object before using it.

### 5.3 Agent and stopping **[code]**

One turn is one model call that returns up to four tool calls. Code builds the start context (papers named by
title, eight search previews, two tables and three paragraphs in full), so easy questions end in turn 1 (28 of 68
held-out questions did). Nothing is classified first. State kept and returned: every turn, what was read, every
search, every computation with its checks. Stopping: an accepted answer; the last turn (only compute and answer
run); or the turn limit, which returns "exhausted" and shows the last computation as unconfirmed. Limits are
settings (`Limits`: 8 turns, 4 calls per turn).

### 5.4 Evidence execution and sufficiency **[code]**

The model points, code fetches and computes. Operations: `value`, `difference`, `extreme` (max or min at a
position), `filter`, `count`. Checks, all in code:

| Requirement | How it is enforced |
|---|---|
| Whole candidate set | Rankings and lists take a column with `rows: "all"`; a subset is refused. Rows leave only under `except` with a reason, and the result lists them |
| Unknown condition | Rows under `unknown` are treated like unreadable rows: set aside only if their own value proves they cannot change the result, else the answer is "qualified" and names them |
| Unreadable structure | Broken rows and unread cells cannot be pointed at; in a column they are unresolved candidates under the same proof rule |
| Scope | A scope must be declared; every value must lie inside it; a "Table N" in the question limits the tables; a paper named by title needs a stated reason for evidence from elsewhere |
| Comparable values | Same unit, same cut-off mark (@k, from the header or else the caption), same part of the cell |
| Second report | For `value`: other cells with the same row texts under the same header inside the scope must be included or dismissed with a reason; different values give status "several" |
| Named candidates | Each must stand in the question, or an alias needs a quote holding both names |
| Read first | Every id used must have been shown in full in this session |
| Bound of a filter | Its number must stand in the question |
| A "nothing" | Reason from a fixed list; the terms must come from the question; every object holding all terms must have been read (on the last turn it is accepted but says "not a complete search"); the explanation may add no number |
| Descriptive answers | Each sentence carries an exact quote from a read object; a number in the sentence must be in its quote |

A computation that fails its checks gets an id but cannot be used as an answer. The final sentence of a
computed answer is built by code from the records.

### 5.5 What disappears **[code]**

Against old evqa: the question type, paper screening and marking, question-specific paper columns, per-passage
extraction, copied values in intermediate schemas, per-cell validation, late linking, the single "not reported"
flag. Against the compiler prototype: the spec with fixed operation, per-table binding calls, blind second
reading, referee, search rounds driven by a spec, the first-column-is-label grid.

## 6. Which checks are code, which are model

| Layer | Who | Notes |
|---|---|---|
| Structure | code | audit above |
| Anchoring (the number is the source's number) | code | by construction: values are never typed |
| Which column, which rows, what a label means | model | the only semantic step; its reasons are recorded per row |
| Compatible measures | code for unit, cut-off, cell part; model for the rest | the code part was too strict once (section 9) |
| Sufficiency (all candidates, all reports) | code | holes: section 9 |
| Arithmetic and ordering | code | |
| Final text | code for computed answers; quoted sentences otherwise | |

No second model reads the first one's work. **[open]** whether one targeted check (given the full table and the
chosen rows) would catch the semantic misses that remain.

## 7. Evaluation design

- Corpus `webis100` (100 papers). Dev 32 questions, held-out 68; gold by code, hashed. Rules, arms and decision
  criteria were written to `runs/research/heldout/criteria.md` and code hashes to `FROZEN.txt` before any
  held-out run.
- Arms: **N** agent + execution (8 turns); **F** same agent, free answer; **S** one call, free answer; **N1** one
  call with execution; **A** minimal answerer (word-overlap retrieval, answer + verify call); **L** compiler-lite
  (once); **E** old evqa (once, every second question). N, F, S, N1, A three times with empty caches.
- Outcomes per answer: fsc (right and supported), right_unsupported, right_unflagged, wrong, unsupported (a value
  where the gold has none), abstained, abstained_ok (value sits in a damaged row), error.
- Limits, stated plainly: the question families were written by the designer of N; held-out differs in instances
  (other research lines, other papers), not in kind. Questions are templates, not independently authored. One
  held-out table excerpt was seen in a dry run after the freeze; no code changed after it.

## 8. Results

RESULTS_BLOCK

## 9. What is still wrong

RESULTS_FAILURES

## 10. Is the agent needed? Is the engine needed?

RESULTS_NEEDED

## 11. Example traces

All from held-out run 1 (`runs/research/heldout/run1/N/<qid>.json`, field `trace`). **[experiment]**

**h55, a ranking under a condition, 1 call.** "In "Improving Passage Re-Ranking with Brinora", which system
achieves the best nDCG@10 on Ulm-QA if only runs with untuned, default parameters at the paper's standard
re-ranking depth are considered?"

```
turn 1  note: Table 2 gives nDCG@10 on Ulm-QA; r8 is labelled tuned, so it is set aside. r5 takes values from [1],
              and nothing says it ran with default parameters, so it goes under unknown.
        compute extreme max, scope {papers: [P43]},
                select P43/T2 column c2 rows all, except {r8: "row label: Brinora-large (tuned)"},
                unknown {r5: "note n1: values taken from [1]; the paper does not say ..."}
        -> k1 ok: Highest of 6 candidates: 0.536 [Brinora-large; Ulm-QA > nDCG@10; P43/T2/r7c2].
                  Next: 0.464 [Brinora-base ...]. Set aside: r8 Brinora-large (tuned) (...)
        answer use k1 -> accepted
```
The model never typed 0.536. The row it was unsure about did not block the answer, because code showed that its
value could not win.

**h31, near-duplicate run names and a second table with another score, 1 call.** "What nDCG@10 did the run
yar-dense-1 obtain in the official evaluation of the Cal Lab 2025?" The note says: "P45/T2 is the official table,
row r4 lists yar-dense-1 with 0.532. The validation table (P45/T1) gives 0.526 for the same run, but that is not
the official evaluation." It computes `value` on `P45/T2/r4c4` with scope `{tables: [P45/T2]}`. Answer: 0.532
[yar-search | yar-dense-1; nDCG@10; P45/T2/r4c4].

**h39, a measure that is not there, 6 calls.** "In "Do Reported Gains Hold? ...", by how much does Fensift-large
outperform BM25 in nDCG@10 on Hal-Legal?" The paper's table for Hal-Legal gives nDCG@20. Turn 1 sees that, then
asks `find all ["Hal-Legal", "nDCG@10"]`: only two other papers hold both. It reads the paper's own section,
checks the other papers' passages, and answers `none` with reason not_reported, scope P69. The first try is
refused by code ("the explanation adds no number: 4", it had written "Table 4"); the second is accepted. Final
text, built by code: "Not reported. ... Looked in P69 for 'Fensift-large', 'BM25', 'Hal-Legal', 'nDCG@10': 0
object(s) hold all of them; all were read. Closest: 0.540 [Fensift-large; nDCG@20; P69/T4/r5c2]; 0.334 [BM25;
nDCG@20; P69/T4/r1c2]". It did not compute the nDCG@20 difference and did not use the other papers.

**h33, a value only a figure shows, 7 calls.** The agent reads the figure object (caption only), its raw source
(an image link), the section around it, and the three other objects that hold the system and the measure, then
answers `none` with reason only_in_figure and the default-depth value as "closest". Four of the seven turns were
spent re-checking; this is the typical cost of an honest "nothing".

**h25, a row damaged on purpose, 7 calls.** The table view shows `r4 BROKEN (4 cells under 5 columns)`. The agent
reads the raw source, sees two values run together in one cell, and answers `none` with reason unclear: "The
Oriada row of the effectiveness table is malformed in the source, so its Wex-Web nDCG@10 cannot be read as a
checked value". The free-answer agent (F) read the raw row and gave the right number. Both are defensible; the
engine's refusal is the strict one.

## 12. Recommendation

RECOMMENDATION_BLOCK

## 13. Reproduce

```
# corpus (about 10 minutes, 317 Haiku calls; replies cached in runs/webis-grow/calls.jsonl)
cd services/paper-factory
PYTHONPATH=src python3 -m paperfactory.grow write --out runs/webis-grow --workers 8
PYTHONPATH=src python3 -m paperfactory.grow export --run runs/webis-grow --domain webis100
PYTHONPATH=src python3 -m paperfactory.grow questions --run runs/webis-grow --out ../../data/seed/webis100/questions

# structural audit (no model)
cd backend && uv run python ../experiments/research-eval/audit.py

# one arm on the dev questions
EVQA_LM_CACHE=$PWD/../runs/research/llm-cache.jsonl EVQA_MAX_CALLS=8 uv run python -m evqa.research \
  --questions-file ../data/seed/webis100/questions/dev.questions.jsonl --out ../runs/research/dev/N
python3 ../experiments/research-eval/score.py ../runs/research/dev ../data/seed/webis100/questions/dev.gold.json

# the held-out runs, the hidden-row test, tests
bash experiments/research-eval/run_heldout.sh 1 2 3
cd backend && uv run python ../experiments/research-eval/controlled.py ../runs/research/controlled [--silent]
cd backend && uv run pytest -q evqa/tests/test_research.py
```
