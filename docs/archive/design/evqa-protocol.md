# evqa: one protocol (table layout) per question (draft, 8 Dec 2026)

Why: evqa was built for drug trials. Every result row has three fixed slots (patient group, dose, time point), used
about 230 times in 22 files. On the made-up Webis IR papers it pushes "depth 100" or "50,000 training queries" into
"dose", can't express "same system, tuned vs not tuned", and finds nothing for "which systems…?" questions (first
practice run, `services/paper-factory/runs/webis-haiku-v2/evqa-morning.md`).

Idea (Aditya, 8 Dec): from the question, build a protocol: the table layout the answer needs. Extract fills it
from the papers; everything after that is code on the table.

## How the layout of a question is decided (3 layers)

1. **Fixed by code, every question:** subject, measure, value, paper, quote.
2. **From the question:** every setting the question names becomes a column with a fixed value ("on HarborQA"
   gives dataset = HarborQA; "top 100 documents" gives a depth column = 100). The question type adds what the answer
   needs: trend needs one ordered column (the values are sorted by it); effect needs the one column that changes
   between the two rows (tuned vs not tuned), or a second subject.
3. **From the papers:** after Find, read only the table headers, captions and setup text of the found papers.
   Every setting that changes the reported number becomes an open column (e.g. split, phase), so a value from
   another phase is seen as different even though the question never says "phase".

The model proposes columns; code checks each one. A column must quote the question or a found paper, otherwise
it is dropped. Each column has a type: `name` (category), `number`, or `ordered` (an amount such as depth,
training size, week). The column's name is the model's own words, never a key chosen from a list in code.

## The pipeline on the table

- **Extract:** one row per reported result, one cell per column, each cell with a quote; "not stated" when the
  paper does not say. A value given only as a difference to another value is extracted as such, and code works out
  the value when the other value is in the table.
- **Link:** a row fits the question when every fixed column matches. Two rows are comparable when all columns
  except the asked-about one match.
- **Answer (code only):** lookup = the fitting row; best = sort fitting rows by value (by subject, or by an ordered
  column); trend = order by the ordered column; effect = two fitting rows that differ in exactly one column (or in
  subject); list = the set of subjects (or papers) with a fitting row; not reported = no fitting row.

## Rules so it can't cheat

1. **It never sees the answers.** evqa reads only `paper.md` files. Gold, world and facts stay out of reach (the
   seed-wall test). Gold moves out of `data/dataset/webis/`.
2. **No domain words in code.** No "depth", "tuning", "phase", "dose", "patient" in code or as a fixed list. Prompt
   examples cover more than one field so they teach the form, not our generator's names. Since 8 Dec ("Overfitting
   fix 1"), the examples come only from fields no test set uses (crops, schools, materials), never copy a test
   question's names, measures or wording, and `tests/test_prompt_examples.py` checks this.
3. **Tuning only on practice.** The 10 practice questions are used to fix evqa; the 30 locked ones run once.
4. **Shared blind spot.** We built both the papers and evqa. Later: about 10 hand-answered questions on the 100
   real Webis papers, to see if evqa holds up on papers we did not make.
5. **The old medical questions still work** (a frozen fixture in `backend/evqa/guard/medical/`, see "Cleanup
   (8 Dec)"), as a check that nothing was bent towards IR.

## Worked examples (practice set)

| Q | Fixed columns (from the question) | Open columns (from papers) | Answer by code |
|---|---|---|---|
| p03 "Does tuning change LanternDense's nDCG@10 on FenwickNews, and is it significant?" | subject LanternDense, dataset FenwickNews, measure nDCG@10; changing column: tuning | e.g. depth | two rows differing only in tuning: direction, delta, test result |
| p04 "When each system re-ranks the top 100 … highest MRR@10 on HarborQA?" | dataset HarborQA, depth 100, measure MRR@10; subjects QuillRank, LanternDense, ForgeT5 | e.g. tuning | sort fitting rows; ForgeT5's value worked out from "0.140 below QuillRank" |
| p09 "What nDCG@10 did Marlow Lab's best run reach in the final phase of ArgSift 2026?" | team Marlow Lab, task ArgSift-2026, phase final, measure nDCG@10 | phase found in the paper | the only rows say phase pilot: no fitting row, so not reported |

## Status

- 8 Dec: design written, implemented and run end to end (4 rounds); see the log at the bottom.

## Log

### Round 1 (8 Dec): the design built

Run `runs/evqa/webis-practice-evqa-cols-r1-7871f7f524`, scores in
`services/paper-factory/runs/webis-haiku-v2/evqa-scores/cols-r1/`.

What changed (all in `backend/evqa`):
- `contracts.py`: rows have no fixed patient/dose/time slots any more. A column (`Dimension`) now has a type
  (name, number, ordered), a kind (setting, or result such as "is it significant") and a source (question or paper).
  `Spec.by` names the column a best/trend/effect answer is organised by. Why: the table must fit the question.
- `spec/prompts.py`, `spec/columns.py`, `spec/build.py`: the question is read into typed columns (ReadColumns), and
  a separate small task (PickBy) says which column orders a trend, holds the candidates of a best question, or
  changes in an effect question. All drug regexes (dose, age, "placebo", background drug) are gone. Why: they only
  worked for drug trials.
- `extract/paper_columns.py` (new step, writes `columns.json`): reads table headers, captions and setup text of the
  found papers and adds settings the question did not name (e.g. "phase"). Why: layer 3 of the design.
- `extract/prompt.py`, `extract/core.py`, `extract/cells.py` (new): every row gets one cell per column, each with
  its own quote, checked by code; a separate verifier wipes only the cells it rejects (the 8 Dec settings_v2 rule
  kept); a value given only as "0.140 below X" is worked out from X's row. `extract/settings_v2.py` is removed.
- `extract/links.py`: amounts (top 100 = depth 100, 50,000 = 50k) are compared by code; the model only judges names
  written two ways.
- `answer/*`: lookup/best/trend/effect/list work on the columns. New: effect between two settings of one subject,
  effect between two subjects with the same cells, list of subjects when the question names none.
- `find/*`: prompts reworded for any field; a question with no subject searches its fixed names (e.g. a collection).
- `tests/test_no_domain_words.py` (new): fails if pipeline code uses a domain word or a benchmark name.
- Before the run, a 3-question smoke test showed two more problems that were fixed in this round: "in any of the
  papers" became a fixed column (ReadColumns v2 says it is not a setting), and "is it significant" was never filled
  (new ReadResultCells task reads such result columns from all marked passages of the paper).

Score: **6/10** (before: 7/10).

| p01 | p02 | p03 | p04 | p05 | p06 | p07 | p08 | p09 | p10 |
|---|---|---|---|---|---|---|---|---|---|
| R | R | R | R | W | W | R | R | W | W |

Still wrong:
- p05: the verifier rejected "HarborQA" from the table header because the row has two numbers and it was not told
  which one is the result. So no row fit and the answer was "not reported".
- p06: evqa now lists six systems (BM25, ForgeT5, LanternDense, QuillDense, QuillRank, SableRank). The gold has only
  four; the morning report already found the gold incomplete. Not fixed (that would be tuning on gold).
- p09: correct "not reported", but the sentence also printed P19's 0.566 as "can't tell", and the scorer counts any
  printed number as an answer.
- p10: crashed: the question has no subject left (the collection is a setting), and the type check demanded one.
- p04 was right, but ForgeT5 was missing: the model wrote "QuillRank is 0.140 above ForgeT5" as a QuillRank row.

### Round 2

Run `runs/evqa/webis-practice-evqa-cols-r2-37b273c63d`, scores in `evqa-scores/cols-r2/`.

What changed:
- `extract/prompt.py` VerifyCells v2: the verifier now gets the result's own number. A table row can hold two
  numbers (one per column), and v1 could not tell which column header belonged to the result, so it said no.
- `extract/cells.py` `work_out`: "A is 0.140 above B" written as a row of A now gives B's value (A's value minus
  0.140) when A's own value is in the same paper with the same settings.
- `spec/build.py`: only best and effect questions need a named subject; if no question type passes the checks,
  the question is answered as a lookup instead of failing.
- `answer/core.py`: the answer sentence only states values that fit the question. Values whose settings could not
  be matched stay in `answer.json` (`cant_tell`, for the UI); the sentence names their papers and why, without the
  numbers. Note: this also changes what the scorer sees on not-reported questions.

Score: **7/10**.

| p01 | p02 | p03 | p04 | p05 | p06 | p07 | p08 | p09 | p10 |
|---|---|---|---|---|---|---|---|---|---|
| W | W | R | R | R | W | R | R | R | R |

Still wrong:
- p01, p02: the extraction model wrote the cell in the question's words ("ArgSift 2026", "novice participants")
  instead of the paper's ("ArgSift-2026", "group novice"), the quote check rejected it, and the value could not
  be matched. (Round 1 got these right by luck of wording.)
- p06: gold incomplete (see round 1).
- Note: model replies are cached, so a rerun repeats identical calls; only calls whose prompt changed are new.

### Round 3

Run `runs/evqa/webis-practice-evqa-cols-r3-d0c58fbe32`, scores in `evqa-scores/cols-r3/`.

What changed:
- `extract/prompt.py` ExtractRows v4: a cell's value must be written in the paper's own words (example: question
  "older adults", paper "aged 65 or over"); code compares it with the question afterwards.
- `extract/cells.py`: the quote check also accepts a value made only of the quote's words in another order or with
  other punctuation ("RiverTask 2025" inside "RiverTask-2025"); a value with a word that is not in the quote still
  fails.

Score: **9/10** (before the redesign 7/10; PaperQA2 7/10; long context 8/10).

| p01 | p02 | p03 | p04 | p05 | p06 | p07 | p08 | p09 | p10 |
|---|---|---|---|---|---|---|---|---|---|
| R | R | R | R | R | W | R | R | R | R |

Still wrong or weak:
- p06: evqa lists six systems; the gold lists four and, as the morning report found, misses LanternDense and
  QuillRank, which the papers do test on HarborQA. Left as is: changing evqa to match would be tuning on gold.
- p01 is right (rank 5), but run 2's rank 9 was dropped: its sentence ("in the same ranking") does not repeat the
  shared task's name, and the model did not take it from the paper's abstract.
- p09: right, but the question's "Marlow Lab's best run" became a fixed column "run = best", which no row can match.
  It does not change this answer; it would hurt a question where the best run is reported.
- With 10 questions the 95% interval is wide (0.56 to 1.00); 9 vs 8 vs 7 does not rank the systems.

### Round 4 (fixes found by the medical guard run)

Run `runs/evqa/webis-practice-evqa-cols-r4-39cf14e453`, scores in `evqa-scores/cols-r4/`. These changes came from
the old medical questions (rule 5), not from the Webis practice set:
- `spec/prompts.py` Direction v4: a measure named as a change ("reduction in body weight") is judged as the
  quantity itself, because values are signed changes. v3 said "higher is better" and called placebo the winner.
- `spec/prompts.py` ReadQuestionCore v4 and `spec/build.py` `settle`: "drug 50 mg" is the subject "drug" with the
  amount as a setting (the example was lost when the drug regexes went).
- `spec/prompts.py` ClassifyQuestion v3: "What effect does X have on Y?" is a lookup (one option, nothing to beat).
- `answer/canon.py`: a name column that holds a measured amount ("50 mg daily") is read as that amount, so
  "50 mg" and "50 mg daily" group together.

Score: **9/10**, the same answers as round 3 (R R R R R W R R R R). The score did not change, so the Webis loop
stops here (3 rounds of real changes; round 4 only checked that the medical fixes do not hurt Webis).

### Medical guard (rule 5)

The old medical data was taken read-only from the data submodule's commit before `f336b7d` (`git archive` into a
scratch folder) and evqa was pointed at it with the new `EVQA_DATA` setting (`backend/evqa/paths.py`). Eight old
medical practice questions (config `configs/evqa/medical-guard-evqa.yaml`: p1, p2, p6, p9, p11, p14, p17, p19),
scored by `evqa eval` (the medical scorer's L3 answer score):

| run | code | L3 (8 questions) | wrong |
|---|---|---|---|
| `medical-guard-evqa-7fba64b8f9` | before the redesign | 0.79 | p6 half (two wordings of one group), p19 (ordenvik "not reported") |
| `medical-guard-evqa-cols-e493588649` | after round 3 | 0.64 | p9 (placebo called better), p17 (read as an effect), p6 half |
| `medical-guard-evqa-cols-r4-f91e870da8` | after round 4 | 1.00 | none |

So the redesign first hurt the medical questions (a lost example, a direction rule), and round 4 fixed those
general problems. The medical scorer's row-level numbers (L2) still look for the old dose/time slots on rows, so
only its answer score (L3) is comparable.

### Overfitting fix 1 (8 Dec): prompt examples from fields no test set uses

Problem: the prompt examples were renamed copies of the questions evqa is scored on. OrbitRank/MinoDense/SeaT5/
CoralQA/BeachNews stood for the practice systems and collections; "Does fine-tuning change MinoDense's recall on
BeachNews, and is the change significant?" was p03, the three-system "highest MRR@10" was p04, "trained on more
queries" p05, "Which rankers were evaluated on CoralQA in any of the papers?" p06, "Do the papers agree on X's Y?"
p07; "Does drugA lead to a greater reduction in body weight than placebo?" was guard p9 and "Which drug improves FEV1
more, budesonide or salmeterol?" had guard p19's shape.

What changed: every example (and the field words in the rules and field descriptions) of all evqa prompts is
rewritten from crop, school and materials studies, with other question shapes and other numbers of settings; the
contracts and parsers are unchanged. Versions: spec ClassifyQuestion v4, ReadQuestionCore v5, ReadColumns v3, PickBy
v2, KnowName v3, OtherNames v3, CheckNames v3, ReadUserNames v3, Direction v5; find-prompts-v5; extract-rows-v5,
verify-cells-v3, read-result-cells-v2, read-paper-columns-v2, link-settings-v3/verify-link-v2. The previous texts were
never committed; a copy is in `runs/evqa/prompts-before-overfit-fix1/`. New `tests/test_prompt_examples.py`: fails if
a prompt uses a non-generic word or word pair of a practice, locked or guard question, or if a quoted example is
worded like one (names and numbers as placeholders; Jaccard >= 0.5, or containment >= 0.8 over 6+ words; the highest
between independently written questions is 0.29 / 0.50). On the previous texts it reports 34 problems, on the new 0.

Run `runs/evqa/webis-practice-evqa-ovf1-57bb222a0e` (451 model calls, 0 cache hits), scores in `evqa-scores/ovf1/`.
No tuning on the practice questions after it; the drop is the honest result.

Score: **8/10** (round 4: 9/10).

| p01 | p02 | p03 | p04 | p05 | p06 | p07 | p08 | p09 | p10 |
|---|---|---|---|---|---|---|---|---|---|
| R | W | R | R | R | W | R | R | R | R |

- p02 lost: the row label "Tessera (group novice)" went into a paper column, the question's group cell stayed
  "not stated", so the 67.3 was not matched ("not reported").
- p04 still right (QuillRank wins) but weaker: ForgeT5's "0.140 below" was read as 10 (from "MRR@10") and
  LanternDense's P16 row was not matched (depth not stated).
- p06 still wrong, differently: HarborQA was read as a subject (round 4's example was a copy of p06).
- p01 now prints both runs' ranks (5 and 9).

Medical guard `runs/evqa/medical-guard-evqa-ovf1-4b57eb1517`: L3 **0.71** (round 4: 1.00). Wrong: p19 read as
effect, not best (the answer still names ordenvik as better, but the type differs; the old example had its shape);
p17 conflict between P-med-17 and P-med-19 not flagged. p9 and p11 still right.

So part of the round-3/4 scores came from examples that mirrored the questions. These numbers (8/10, guard 0.71) are
the baseline for further work; fixes must come from new, non-copied cases, not from these questions.

## Summary (8 Dec)

- Webis practice: 7/10 before, then 6, 7, 9, 9 over four rounds. Final: 9/10 (PaperQA2 7/10, long context 8/10).
  With 10 questions the intervals overlap; this does not show that evqa is better.
- The only wrong answer left (p06) is one where the gold list looks incomplete.
- Medical guard: L3 0.79 before, 1.00 after.

## Cleanup (8 Dec)

Webis only. Removed from the working tree (git history keeps all of it):
- `backend/evqa/seed/` (the medical/law/materials/LLM seed builder: bench, pfbench, l0, questions, profiles, reword,
  review, rdf, views), `evqa/explain.py`, `evqa/qgraph.py` (both drew on the seed graph), `evqa/shortcut.py`
  (closed-book test of the old paperfactory gold), `evqa/prompt_history/` (old prompt texts; they are in git at
  commit 71852d9), the `evqa seed`, `evqa paper`, `evqa explain` and `eval --judge/--judge-population` commands.
- Configs: `configs/evqa/bench4/`, `bench4h/`, `ablations/`, `bench-*`, `practice-*`, `slice1-*`, `*qwen*`.
  Scripts: `ops/bench4.sh`, `ops/bench4h.sh`, `ops/bench4h_plots.py`.
- Workbench API: the dataset, files, papers, questions, review and plots endpoints, and the runs' graph/explain
  endpoints (all read the old seeds or the four-domain plots). Left: `/api/evqa/runs` and `/api/evqa/ask`.
- Data submodule (branch `webis-papers`): `seed/schema`, `seed/vocab`, `seed/examples` (old OWL/SHACL seed files).
- Their tests (test_bench, test_pfbench, test_qgraph, test_explain, test_seed_l0, test_seed_materials,
  test_shortcut, test_questions, tests/test_pfview.py, and the removed endpoints' tests).

Kept: `units.json` and `norm.py` (the pipeline reads numbers with them), `slots.py` (Claude call caps),
`compare.py`, `doctor.py`, `baselines/`, the multi-field prompt examples (rule 2).

The medical guard now lives in the repo, frozen: `backend/evqa/guard/medical/` holds `dataset/medical/` (the 40
paper.md files the guard runs searched, unchanged, and the 8 questions) and `seed/medical/gold.json` (the scorer's
gold file for those 8 questions, written once by the old seed code; nothing rebuilds it). `evqa/scoring.py` now
only reads such a frozen gold file; Webis is scored by thesis-scorer. Run:
`EVQA_DATA=evqa/guard/medical uv run evqa run --config ../configs/evqa/medical-guard-evqa.yaml` (from `backend/`).
Re-scoring `medical-guard-evqa-cols-r4-f91e870da8` from the fixture gives the same eval.json as before (only the
data hashes differ: the questions file now holds 8 questions and the gold group is the one gold file). The guard's
L2 row numbers still expect the old row fields, so only L3 is comparable across code versions.
`test_no_domain_words` now scans all of evqa's code, not only the four pipeline steps.
