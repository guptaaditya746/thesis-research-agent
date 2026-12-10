# evqa end-to-end review (8 Dec 2026)

Review only. Nothing was run, no model was called, no code or data was changed. Sources:

- `fix4` = `runs/evqa/webis-practice-evqa-fix4-099edc5d47` (complete, 10 questions, made before the caption fix; scored 8/10, wrong: p02 and p06, `evqa-scores/fix4/webis-practice-evqa-fix4.report.json`).
- `ovf1` = `runs/evqa/webis-practice-evqa-ovf1-57bb222a0e` (complete, 451 real calls, no cache hits).
- `caption` = `runs/evqa/webis-practice-evqa-caption-b34611da74` (the run with the bold-caption fix). INCOMPLETE when read: p01 to p05 have answers, p08 has an answer, p06 stopped in extract, p07 and p09 only have spec.json. I use it only for p02 and p04 and say so.
- The model replies were read from `runs/evqa/llm-cache.jsonl` with `grep -F 'Tessera (group novice)'` (15 hits) and `grep -F 'Which interface (system) condition'` (3 hits).
- Gold (analysis only): `services/paper-factory/runs/webis-haiku-v2/evqa-scores/fix4/gold.json`.

Tags: **[observed]** = I saw it in a file. **[inferred]** = my reading, not shown by the files. **[not established]** = the files cannot tell.

---

## 1. Walkthrough: the Tessera novice question

### The source, read by me (`data/dataset/webis/P17/paper.md`)

- Line 62 (caption, bold): `**Table 1.** SUS on Wikipedia. Best value per column in bold.`
- Table header: `| System | Wikipedia |`. The header does not say SUS. The caption does.
- Rows: `| Tessera (group all participants) | 71.7 ± 11.7 |`, `| Tessera (group expert) | **72.0 ± 11.2** |`, `| Tessera (group novice) | 67.3 ± 9.1 |`.
- So the facts sit in three places: the measure (SUS) in the caption, the collection (Wikipedia) in the header and caption, the group (novice) in the row label, 67.3 in the cell. The row label puts the system and the group in one cell: "Tessera (group novice)".
- The practice question p02 does not say "Wikipedia". The version you asked about ("... on Wikipedia?") has no cached run. What I say about Wikipedia below is **[inferred]**.

### Stage by stage (fix4 p02; ovf1 gave the same files)

**Spec** (`spec/build.py`, `spec/columns.py`, `spec/prompts.py`; `p02/spec.json`)
- Got: the question text only.
- Decided: type lookup; subject "Tessera search interface"; measure "mean SUS score"; one fixed column `participant_group = "novice participants"` (name, setting, quote "novice participants").
- Passed on: subject, measure, one filter. This is a good reading. Nothing lost here. [observed]

**Find** (`find/pipeline.py`, `find/passages.py`, `find/prompts.py`; `p02/find.jsonl`)
- Got: all papers. Regex on "Tessera search interface" and "novice participants" found P17. Screen said yes. Marker kept 7 passages: 6 "context", 1 table "value".
- Passed on: the table passage `start 13215`. In fix4 the table text begins at `| System | Wikipedia |`. The caption "SUS on Wikipedia" was NOT in it. Cause: `_CAPTION` only matched plain `Table 1.` and not bold `**Table 1.**`. [observed: `find.jsonl`, and the passage text]
- In fix4 the marker listed `columns: []` for the table. In the caption run it listed `["participant_group"]` for the same table. [observed]
- Extract never reads `Passage.columns` or `Passage.quote` (grep: no use in `extract/core.py`). So that hint ("this passage states participant_group") is dropped even when Find has it. [observed]
- Caption fix, p02: the table is now `**Table 1.** ... + table` (start 13152). The p02 answer did not change. [observed] So the caption is not the cause of p02.

**Paper columns** (`extract/paper_columns.py`; `p02/columns.json`)
- Got: the question, the one question column, and per paper only captions, the FIRST line of each table, and the "context" passages, cut at 1500 chars (`excerpt`, `PAPER_CHARS`). It sees `| System | Wikipedia |`. It never sees the row labels. [observed: cache entry with "Which interface (system) condition"]
- Decided: a new open column `interface_condition` ("Which interface (system) condition?"), quote `| System | Wikipedia |`. This is the subject column of the table: it restates the subject. The prompt says "Not the subjects" (`ReadPaperColumns`), and the model did it anyway. [observed; the cause is the model's reading]
- Passed on: two columns, one fixed (`participant_group`) and one open (`interface_condition`). Extract's spec text now also says "write a row for every value of the open columns: interface_condition" (`extract/core.py:spec_text`).

**Extract** (`extract/core.py`, `extract/prompt.py`, `extract/cells.py`; `p02/settings.jsonl`) - THE FIRST FAILURE
- Got (cache entry, no caption, columns `participant_group` and `interface_condition`): paper title and abstract, 7 setup passages, the table, the question, and `columns = [{"key":"participant_group","fixed":"novice participants"}, {"key":"interface_condition","fixed":""}]`.
- The model's reply [observed]: one row, subject "Tessera search interface", raw "67.3", row quote `| Tessera (group novice) | 67.3 ± 9.1 |`, and two cells:
  - `participant_group`: value **"novice participants"**, quote the whole row.
  - `interface_condition`: value **"Tessera"**, quote the whole row.
- The brief says "the group label went into a paper-discovered column". That is not what the cache shows. The group did NOT go into the paper column. The group was in the right cell (`participant_group`), but the model wrote the question's words ("novice participants") as the value, not the paper's ("group novice"). The paper column got the system name only ("Tessera"). The protocol note for ovf1 ("the row label 'Tessera (group novice)' went into a paper column") is a loose reading: the label was in the quote of that cell. Fix4 and ovf1 `settings.jsonl` are identical, and fix4 had 8 of 8 extract cache hits, so fix4 reused the ovf1 reply. [observed; "same reply" is inferred]
- Code check (`cells.py:check_cells`): the value must be inside the quote. "novice participants" is not in "Tessera (group novice)" because the word "participants" is missing. Error: `participant_group: value is not copied from the quote`. The cell becomes `not stated` with a note, and the row stays. [observed]
- The blind verifier (`cells.verify`) then saw only ONE candidate: `interface_condition = Tessera`, and said supported. The wiped cell never reached it. [observed]
- What was lost: the fact "this row is for novices" (the paper states it in the row label). The loss happened in the code check, after the model had put the right row and the right column together. Cause chain: model interpretation (it copied the fixed value, although the prompt says "Write a cell's value in the paper's own words, copied from its quote, even when the question words it differently") + a downstream rule (any miss becomes "not stated" and there is no repair call) + the schema (one string "not stated" for "absent", "rejected" and "unverified").
- Sensitivity [observed]: an older extract call for the same table, with only one column and a slightly different measure definition, wrote value "novice" in one reply (cache entry 5) and "novice participants" in another (entry 4). One word decides between a good answer and "not reported". The prompt history says the same thing happened in round 2 (`docs/design/evqa-protocol.md`, "Round 2": p01 and p02) and was "fixed" by prompt v4; it came back in ovf1 and fix4.
- The prompt itself contains two opposite rules in one place: "Name subject and measure with the question's words" and "a cell's value in the paper's own words". [observed] Whether this confuses the model is **[inferred]**. The `fixed` value inside the `columns` JSON is also a ready-made phrase to copy. [inferred]

**Link** (`extract/links.py`; `p02/links.jsonl`)
- Got: the question's cell set (participant_group = novice participants) and the row's cell set (participant_group = not stated, interface_condition = Tessera).
- Decided by code, no model call: `by_code` -> `per_column` -> a side "not stated" -> verdict **unknown**, note `not stated: participant_group`. [observed]
- Had the cell kept "group novice", `canon.same("name", ...)` returns None for two different wordings, and the model link (generator plus blind verifier, with quote checks) would have judged "novice participants" vs "group novice". That is the right place for that decision. [observed from code; the outcome is inferred]
- Passed on: verdict unknown. The reason says "not stated". The cell's note (`value is not copied from the quote`) is not used by Link. So the two cases "the paper does not state it" and "we threw away what the paper states" look the same. [observed]

**Answer** (`answer/core.py:lookup` and `run`; `p02/answer.json`)
- Got: one row, link unknown.
- Decided: `fits()` is false -> `cant_tell` has the row (value 67.3, "not stated: participant_group"); `used` is empty -> `not_reported = True`, sentence starts "Not reported in the papers." and then says "1 other value(s) were not used because their settings could not be matched". [observed]
- The headline is a claim that the paper has no answer. The truth is: one value was found and could not be checked. `answer.not_reported` is a boolean and is true whenever `used` is empty, whatever is in `cant_tell`. That is a downstream rule. [observed]
- The 67.3 is deliberately kept out of the sentence (`answer/core.py:run`, comment "a value whose settings do not match the question is not an answer"). The scorer reads the sentence, so it scored p02 wrong. [observed: fix4 report; the scorer rule is inferred from the report]

**What the "Wikipedia" variant would do** [inferred, not run]: the spec would add a fixed collection column. The cell "Wikipedia" is inside the header quote, so it would pass the code check, and the verifier would likely accept it. The group cell would fail the same way. So adding "on Wikipedia" does not remove the first failure. [not established until it is run]

### What followed the first loss

- The row's cells: group `not stated`, so no link -> no fit -> `not_reported`. Everything after the extract step was correct given its input.
- `prune` kept `interface_condition` (one row only, `len(kept) >= 2` is false), so the answer table shows a column "interface_condition (found in the papers)" that holds only "Tessera". [observed: `answer.json` columns]
- Cost for this one question (ovf1, real calls): 26 calls, about 176k tokens (spec 7, find 10, columns 1, extract 8). 7 of the 8 extract calls read the 6 context passages and the table one by one; one of them gave a row. [observed: `events.jsonl`; "7 of 8 gave no row" is inferred from `settings.jsonl` holding one row]

---

## 2. Recurring problems (7)

1. **A rejected cell is wiped without a repair call, and the reason is lost.**
   `extract/cells.py:check_cells` (and `verify`, which also sets `NOT_STATED`) turn any failed check into "not stated". `docs/prompt-writing.md` asks for one bounded repair call with the failed task, the rejected output and the failed check. Spec and Link have it (`spec/columns.py:select`, `links.py:judge`); Extract cells do not.
   Examples: p02 (`participant_group`), and p07 P16 (`tuning_setting: value is not copied from the quote`, `settings.jsonl`). Across 8 questions in fix4, p02 and p07 are the only two check failures I found. [observed] So the rule rarely fires, but when it fires on the filter column the answer is lost.

2. **One word, "not stated", stands for three different facts: the paper is silent, the code rejected the cell, the verifier rejected it (or could not read).**
   `cells.py` writes `NOT_STATED` for all three; `links.py:by_code` reports "not stated: <column>"; `answer/core.py` writes "Not reported in the papers." when nothing fits, even if `cant_tell` holds a value.
   Examples: p02 (value found, headline "Not reported"). p04 fix4: "not reported for LanternDense" while P16 gives 0.353 at depth 100 and the same sentence lists it as "not used" (the depth was in the caption). p09: P19 really never names a phase, and the output has the same shape as p02. A reader cannot tell p02 from p09 without opening the files. [observed]
   Scoring note: p09's gold is "not reported", so the p09 answer is scored right. It is right for the wrong reason: P20's near miss ("marlow-bestrun-1 (phase pilot) 0.549", a different team's notebook) was never found, because P20 was never a candidate (`find.jsonl` of p09 holds only P19; regex found only "Marlow Lab"). Whether the Find agent tried "marlow" is **[not established]** (`details.agent` is empty).

3. **Facts that live in a caption or a header are not given to every stage that needs them.**
   `find/passages.py:_CAPTION` missed bold captions (fixed today, uncommitted). Effects seen: p04 P16 lost its depth (`not stated: re_ranking_depth`); p09 screen said "unsure ... only the Table 2 caption, not the values". Caption run p04: LanternDense 0.353 [P16] is now in the answer. [observed]
   Related, still open: `paper_columns.excerpt` shows only the first line of each table, never the row labels, and it has its own caption regex `CAPTION` (does not match `__` or `*`); `Passage.columns` from Find is not used by Extract. Row labels carry settings in these papers ("QuillRank (training queries 1000)", "marlow-bestrun-1 (phase pilot)"). Whether this hurts a paper column is **[inferred]**; no fix4 answer depends on it.

4. **A filter is read as a subject, so a list answers the wrong question.**
   `spec/build.py:settle`: "a span read both as a subject and as a fixed column value is a setting when other subjects remain, else the subject (the column is dropped)". p06 "Which systems have been evaluated on HarborQA": the spec has the subject "HarborQA", no column, no measure; the answer is "4 papers report HarborQA: P1; P11; P15; P2" (a list of papers, not of systems). The extracted rows have `subject = HarborQA` for table rows whose row label is the system ("| ForgeT5 | 0.561 |"). [observed] That `settle` produced this is **[inferred]** (no spec log kept; ReadQuestionCore has no example of "which X ... on <dataset>").
   Same answer, second bug [observed]: `answer/core.py:_fact_key` does not include the measure. For a list question (no measure) it put "MRR@10 0.507 (P1)" and "re-ranking candidate depth 100 (P2)" in one fact and printed "The papers disagree - ... P1 0.507 vs P2 100".

5. **Paper columns that restate the subject or have nothing to do with the question.**
   `interface_condition` (p02, from the header word "System"), `relevant_count_per_query` (p09, from a sentence in P19's abstract-like text), `training_size` typed as "name" (p04, from a sentence about a table). `paper_columns.prune` cannot drop a column that holds one row (`len(kept) >= 2`). Each extra column adds a cell to every extract call and a place for a wipe. [observed] Impact on a result: none seen in fix4 except extra prompt text; the p02 failure happens with and without the extra column (the older cache entries have only one column). [observed]

6. **A selection ("best run", "rank reached") is not an operation in the table.**
   p09 "Marlow Lab's best run": type lookup, `run` open column; if the phase had been stated the answer would list both runs (0.566 and 0.562). p01 prints "5 [P19]; 9 [P19]" for "What rank did team Marlow Lab reach". The gold accepts it. The model reading of "best" as an operation (take the max over rows) versus a filter ("run = best") has no home in the contracts. [observed for the output; the importance is **[inferred]**, low until a question needs it]

7. **Cost and independence.**
   Every "context" passage is sent as its own ExtractRows call (`extract/core.py:run`, `jobs = ... for p in h.passages`) and also appended to every call as `setup`. p02: 8 extract requests for one value; p06: 75 extract requests and 49 find requests (ovf1). Generator and verifier are the same model (`config.yaml`: `claude-haiku-5-5` for all steps), so a verifier "yes" is correlated evidence (`docs/prompt-writing.md`). In fix4 the verifier rejected 1 candidate in 9 questions (p07 `differing_setting`, plus one unreadable reply); whether it is a rubber stamp or the generator is good is **[not established]**.

**"Prompts are too rigid": tested, mostly not supported.** The Extract prompt already says to use the paper's words and shows an example. The model did not follow it; a code rule then turned one miss into total loss. The brittle part is the interface (value must be a substring of quote, one wipe state), not the instruction text. The two opposite wording rules in the prompt (item 1 above) are a smaller, separate suspect.

---

## 3. Smallest change to test first

### Where the evidence points

First loss: Extract, in the model's cell value and then the code rule and the one-state schema. The prompt instruction is not the main lever (it is already right). The interface to change is:

1. a failed cell gets one repair call (new small task; no change to `ExtractRows`);
2. a failed cell keeps its reason as a state (`unreadable`), separate from `not stated`, and Link and Answer read that state.

Do NOT edit this instruction yet (quoted for the record, `extract/prompt.py`, ExtractRows): "Write a cell's value in the paper's own words, copied from its quote, even when the question words it differently (question "heavy clay", paper "clay content above 40%" -> value "clay content above 40%")". If the repair does not help, the second experiment is to stop showing the extractor the question's phrase in the `columns` JSON (`extract/core.py:columns_json`, key `fixed`) and to compare. That is a prompt-input change, tested second.

### Proposed task: RepairCell (one task, one typed output)

- Purpose: re-read one cell of one result that failed a code check, and either copy the setting from the source or say it is not stated.
- Inputs (all code-built, no gold, no earlier model reasoning):
  - `column`: `{key, question}`.
  - `result`: the sentence or table row that holds the number, and the number.
  - `source`: the passage text with its caption and header lines, plus the setup passages.
  - `rejected`: the cell the model gave `{value, quote}`.
  - `failed_check`: the code's message, e.g. `value is not copied from the quote`.
- Output: `{column, value, quote, state}` where `state` is `stated` or `not_stated`.
- Acceptance (code): the same checks as today (`quote` anchored in the paper, `value` inside `quote`, no number of the value missing from the quote); and, new, the value must not contain the result's own number. At most 1 repair call per cell. A repaired cell still goes to the blind verifier (`cells.verify`) exactly as now.
- If the repair also fails: the cell state is `unreadable` (value kept in a note, not in the table). Link: `unreadable` -> verdict unknown with the reason "cell could not be read" (still no model call). Answer: when `used` is empty and `cant_tell` is not, the sentence starts with "Could not determine: ..." and keeps `not_reported = False`; "Not reported in the papers." is only for no row and no cant_tell. This follows "a value that disagrees vs one that could not be verified vs a missing fact".
- The model does not compare the cell with the question; Link does (model plus blind verifier plus quote checks, as now). Code keeps anchors, schema, stopping.

Examples (fields: transport, energy, ceramics; chosen to avoid the words of the practice, locked and guard questions, `tests/test_prompt_examples.py`):

1. Normal. Column `{key:"tilt","question":"Which panel tilt?"}`; result `| Array B (tilt 35 deg) | 18.2 |`; rejected `{value:"35 degrees", quote:"| Array B (tilt 35 deg) | 18.2 |"}`; failed check "value is not copied from the quote". -> `{column:"tilt", value:"tilt 35 deg", quote:"tilt 35 deg", state:"stated"}`.
2. Confusing (the setting is in a header, the row label is something else). Column `{key:"year"}`; source `| Route | Delays 2022 |` and row `| Line 4 (night service) | 12.5 |`; rejected `{value:"2022 season", quote:"Line 4 (night service)"}`. -> `{value:"2022", quote:"Delays 2022", state:"stated"}`. The row label states service type, not year, so the old quote was wrong.
3. Insufficient evidence. Column `{key:"kiln_temperature"}`; result `| Tile C | 41.0 |`; source with no temperature anywhere; rejected `{value:"1200 C", quote:"| Tile C | 41.0 |"}`. -> `{value:"not stated", quote:"", state:"not_stated"}`. (This case must stay "not stated", not become "unreadable".)

### What would show improvement

On the saved failure: fix4 `p02/settings.jsonl` should show `participant_group = "group novice"` after the repair (or a short span of the row label), the link `participant_group` judged by the model (not by code "not stated"), and `answer.json` with 67.3 in the table, not `not_reported`. Also: p07 P16 `tuning_setting` kept or honestly `unreadable`. A clean pass does not prove the repair works; it needs section 4.

---

## 4. Controlled comparison (to be run later, not by this review)

Rules: practice papers and practice questions only. The 30 locked questions stay out. The practice questions were already used to tune evqa (`docs/design/evqa-protocol.md`), so "fresh" cases must be new questions written by hand on the same 20 practice papers (P1 to P20), not copies of p01 to p10, with the answer written down BEFORE the run, from the paper, by a person.

Arms (same model, same papers, same questions, same code except the change):
- A: current code (fix4 code + caption fix).
- B: A + RepairCell + `unreadable` state + the Answer headline rule.
- Optional C: B + no `fixed` phrase in the extract `columns` JSON.

Fresh cases to write (about 12, each of a different shape): (a) a row-label setting like P17 (group, phase, tuning in the row label) with and without the collection in the question; (b) a header-and-caption setting like P16 table 2; (c) a question about a setting the paper never states (must stay "not reported"/"could not determine"); (d) a pair or a "best of" with one value only in a caption; (e) a list question with a dataset filter (p06 shape).

Measure per question and arm (code counts; one person checks 20 percent):
1. Fully supported correct answer: the right value, the right row, a quote that contains the number and the stated settings.
2. False "not reported": the paper states it (row, header or caption) and the answer says not reported or could not determine. Count them separately from "could not determine with a listed value".
3. Unsupported claim: a value or a "disagree" in the sentence that no quote supports (p06's "P1 0.507 vs P2 100" is one).
4. Wrong-but-labelled-unknown: answers that say "could not determine" when the answer is really "not stated" (separates p02 from p09).
5. Calls and tokens per question and per step (events.jsonl `llm.requests`, `calls`, `prompt_tokens`). Baseline from ovf1: 451 calls for 10 questions (spec 73, find 167, columns 8, extract 203), p02 26 calls. Expected cost of B: at most one extra call per failed cell. Cache hits do not count as calls; set `EVQA_ALLOW_CODE_CHANGE=1` only for resumes and use a new run id so arms do not share steps.

Reading the result: with about 22 questions the intervals are wide (the protocol already notes 0.56 to 1.00 for 10). Report counts per failure type and the list of changed answers, not only a rate. Stop rule: B is kept only if false "not reported" goes down, unsupported claims do not go up, and calls rise by less than 5 percent. Keep the failed p02 and p06 files as the preserved failing examples (`docs/prompt-writing.md`: preserve before editing).

Other changes seen but not part of the first test (each needs its own small test): paper-column rule "drop a column whose every stated value is a spec subject name" (`paper_columns.prune`); add the measure to `answer/core.py:_fact_key`; ReadQuestionCore example for "Which X ... on <dataset>" and a rule change in `spec/build.py:settle`; pass `Passage.columns` and the table's row labels to paper columns and extract; one `_CAPTION` regex shared by `passages.py` and `paper_columns.py`.
