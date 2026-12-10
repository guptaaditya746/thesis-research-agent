# kgbench architecture and integrity audit

Date: 2026-12-09. Reviewer: independent, read-only. Scope: `services/paper-factory/src/paperfactory/kgbench/`
(code, prompts, ontology, CONTRACT/README/REFERENCES), its tests, and `runs/kgbench/failed_pilot_001/`.

How findings were checked. "Confirmed" = shown by reading code plus either the pilot artifact or an offline
snippet with a mocked `cfg.ask` (no network, no generation run). "Suspected" = follows from code, not exercised.
Paths are relative to `kgbench/` unless stated. Severity: P0 broken, P1 serious, P2 important, P3 optional.
Existing tests: 44 pass (`uv run pytest -q src/paperfactory/tests/kgbench`); they do not cover the P0/P1 items below.

Limit of this audit: the pilot stopped at the study stage, so there are no papers, ledger, questions or gold to
inspect. Everything after the study stage was judged from code, prompts and mocked runs, using the six study
drafts recovered from `private/calls.jsonl`.

## 1. Executive summary

The stage order is right (knowledge, then papers, then evidence, then questions and gold, then checking) and the
Python-side evidence bookkeeping (verbatim quotes, offsets, hashes) is sound. But the pipeline cannot currently
produce a collection, and several stages that look like safeguards do not act as safeguards.

| # | Sev | Finding | Status |
|---|---|---|---|
| F1 | P0 | Study stage cannot converge: an LLM review is a zero-tolerance gate inside the repair loop, and the repair prompt cuts the previous answer at 12,000 chars (replies are 21-23k), so every "repair" is a near-full rewrite that draws new review issues | Confirmed (pilot) |
| F2 | P0 | A failed run fails identically on every rerun (call cache replays all 12 replies) and saves nothing (no best draft, no `calls_log.json`) | Confirmed (replay) |
| F3 | P0 | `render_table` publishes wrong tables: metric ignored (nDCG caption over recall values), delta labels have the opposite sign, cross-condition deltas sit in the wrong column, all-pairs deltas explode the table | Confirmed (pilot data) |
| F4 | P1 | Ledger keeps only the last paper's judgement of a proposition; a planned misreading is reported as a defect and sent to repair; `deviations` is never read | Confirmed (mock) |
| F5 | P1 | Blind validation cannot reject: "reader could not answer" and "reader disagrees with gold twice" are only flags, and `select` ignores flags | Confirmed (mock) |
| F6 | P1 | Gold is anchored on planned statements, not on what the papers say; no step checks that quotes entail a meaning | Confirmed (code) |
| F7 | P1 | The study "graph" works as a flat list: relations, experiment designs and entity descriptions never reach the writer; rival explanations are invented at brief time outside the graph; the study is never checked against the plan | Confirmed (mock + pilot) |
| F8 | P1 | Stage cache is keyed by name only; README's resume claim is false; manifest can describe prompts/settings that were not used | Confirmed (mock) |
| F9 | P1 | Failed stages still yield a valid-looking output (unrepaired papers, contradicted knowledge, infra errors counted as "bad gold") | Confirmed (code) |
| F10 | P1 | Closed-book check is nominal (prompt tells the model to abstain); `confident` and the `AMBIGUOUS:` marker are never read | Confirmed (code) |
| F11-F18 | P2 | Schema gaps for negative results and causal strength; plan/knowledge prompt conflict; unnatural-paper rules; brittle question filters; non-atomic compare call; crash paths; no number location map; `study.ttl` is not the source of truth | Mixed |
| F19-F20 | P3 | Cost is dominated by hidden thinking tokens (72%), not by prompt size; REFERENCES.md overstates what is adopted | Confirmed |

Verdict: do not run another pilot until F1-F3 are fixed; do not trust a produced benchmark until F4-F6 are fixed.

## 2. Architecture compliance

| Intended property | Verdict | Evidence |
|---|---|---|
| Knowledge before papers | Yes | `generate.py:26-29` |
| Study graph is the single source of truth | No | Downstream reads `private/stages/study.json` (`generate.py:27`, `llm.py:99-107`). `study.ttl` is write-only (`study.py:339`, `generate.py:56`); `load_study` (`study.py:463`) is used only in tests. `CONTRACT.md:23` says the opposite. `llm.ONTOLOGY` (`llm.py:18`) is loaded only by a test. |
| Papers written from connected knowledge | Weak | F7 |
| Questions from finished papers | Partly | Prompt gets full papers plus planned `meaning` strings (`benchmark.py:49-59`, `:125-126`) |
| Gold from published information | Partly | F6 |
| Annotations from real passages | Yes for location, no for meaning | Quotes located and hashed (`annotations.py:38-53`, `:184-215`); entailment never checked (F6) |
| Validation independent | Inputs yes, power no | Blind reader gets papers + question text only (`validation.py:60-76`); decisions ignore it (F5) |

**F7 (P1, confirmed). The graph edges do no work.**
- Relations are dropped before the brief and the writer: `papers.py:178` builds findings from type/status/statement/scope only; used at `:258-260` and `:309-315`. Mock on a pilot draft: writer input has no `relations`, no experiment `description`, no entity `description` (only names, `:249`).
- Cross-paper links come only from `AttributedClaim.about` (`papers.py:185-191`). Pilot drafts: 1-2 cross-paper relations out of 25-28 in all six drafts.
- Rival explanations cannot be stored: `RELS` (`study.py:21`) and `ontology.ttl:28-35` have no "competes with" link; `study.py:275` only counts Hypothesis >= 2.
- `generate_brief.md:30` asks Haiku to invent 0-4 `competing_explanations`. They are not in the graph, not in the ledger, never eligible for questions, and `find_unplanned.md:21` tells the checker to flag "a causal explanation ... that no planned proposition states" as material (`annotations.py:222-225` then sends it to repair). Two stages work against each other.
- Study is not checked against the plan: `study.py:318-320` validates the study alone. Mock: a study with 2 papers instead of the planned 3, and one with an isolated PaperC plus changed title and kind, both return VALID.
- `plan.question_opportunities`, `expected_findings`, `limitations` are type-checked (`study.py:46-48`) and otherwise unused in code.
- Fix: (1) add `competesWith`; (2) pass relations, experiment descriptions and entity descriptions into brief and writer inputs; (3) make rival explanations Hypothesis nodes and give them to `find_unplanned` as planned; (4) add `check_study_against_plan` (same paper ids, years, kinds, experiment ids; every non-first paper has a cross-paper edge).
- Test: unit test that `_write_inputs` output contains each own relation target's statement and each experiment description; `validate_study` fails for the two mutated studies above.

**F18 (P2, confirmed). Two copies of the study.** Fix: either load the study from `study.ttl` on resume and delete `stages/study.json`, or declare the JSON canonical in CONTRACT and call the TTL an export. Note `from_ttl` sorts `systems`/`collections` (`study.py:422`), and table row order depends on that order (`papers.py:40`), so a TTL reload can change table text. Test: `render_table` equal before and after `from_ttl(to_ttl(s))` for a study with unsorted systems.

## 3. Scientific validity

**F1 (P0, confirmed). The study stage cannot converge.** Pilot facts (replayed offline from `calls.jsonl`):
- All six knowledge drafts passed every Python check; all six were rejected only by `review_study` (issue counts 6, 2, 3, 2, 4, 4; each round names different ids).
- `llm.py:95` puts `reply[:12000]` into the repair prompt; drafts were 21,040-23,336 chars. Reply 5 says so: "The previous answer was cut off after K16, so I rebuilt the full set." Between consecutive drafts only 4-15 of ~36 statements stayed the same; results went 11, 15, 8, 21, 21, 6. `REPAIR` (`llm.py:69-75`) says "Change only what the checks require", which the truncation makes impossible.
- The review is a hard gate with no severity and no memory: any string fails the draft (`study.py:318-325`); the reviewer is free to find something new each time. It also applies rule 6 per paper ("PaperC has no pair of competing hypotheses") though `review_study.md:18` and `study.py:275-278` mean it per collection.
- Fix (minimal): (a) remove the truncation; (b) make repair a patch: Haiku returns only `{"replace":[propositions], "delete":[ids], "results":[...]}` for the ids named in the issues and Python merges; (c) re-review only the changed ids against a fixed issue list; accept when no blocking issue remains, else stop after N rounds and keep the best draft with open issues recorded; (d) reviewer returns `{id, kind 1-6, blocking}` and Python drops kinds outside 1-6.
- Test: replay test with the pilot `calls.jsonl` as fixture asserting the repair prompt contains the whole previous answer; mocked reviewer returning one issue on K09 asserts all other statements are byte-identical after repair.

**F12 (P2, confirmed in pilot). The plan and the knowledge rules contradict each other.** `plan_study.md:15-18` invites strong contribution claims; the pilot plan says PaperA measures "length alone" and PaperB "isolates the effect". `generate_knowledge.md:4-5` says keep the plan, and `:47-48` demands a Limitation that blocks a causal conclusion. The last review failed on exactly this ("PaperA's contribution says ... 'with length alone', but K09 states the length trend is confounded"). Also: all three pilot titles end in "(working title)" and would be published as is (`papers.py:118-119` enforces the title); the plan carries a stray key `PaperA_note` that `check_plan` accepts.
Fix: let knowledge generation rewrite `contribution` (say so in the prompt) or have Python build it from the paper's ResearchObjective; reject titles matching `working title|draft|TBD`; reject unknown plan keys. Test: `check_plan` fails on the pilot `plan.json`.

**F11 (P2, confirmed by reading; partly by pilot data). The schema cannot carry several distinctions the brief asks for.**

| Distinction | State | Evidence |
|---|---|---|
| Motivation / method / assumption / hypothesis / observation / result / interpretation / limitation / attributed claim | Typed | `study.py:19-20` |
| Hypothesis vs finding | By convention only | Prompt rules `generate_knowledge.md:29-36`; Python does not check type/status pairs. Draft 1 had three Hypotheses with status `tested`. |
| Unsupported vs contradicted | Not representable | No "fails to support" or "inconclusive" relation or status (`study.py:21-22`). `contradicts` appeared 0, 0, 0, 1, 4, 1 times across drafts. |
| Negative / inconclusive findings | Not required | No rule in `study.py:260-278` |
| Correlation vs causation | LLM review only | No `claim_strength` on propositions, no `design` on experiments |
| Experimental boundaries | Free-text `scope` | Result `condition` is not checked against `experiment.conditions`; draft 4 has results whose condition is not in the experiment. Experiments may have no results: in draft 6, X3, X4, X5 (all of PaperB and PaperC) had none. |
| Intentional vs accidental disagreement | Stored (`fidelity`), then lost | F4 |
| Numbers in statements agree with results | LLM review only | `papers.py:100-104` adds statement numbers to the allowed set unchecked. Draft 4 K32 states 0.22 and 0.12, which are not in results or derived. |

Fix: add `claim_strength: causal|associational|descriptive`, experiment `design: controlled|observational`, relation `failsToSupport`, status `inconclusive`. Add Python rules: Observation/Result need an experiment with results; Hypothesis `tested` needs an incoming supports/contradicts/failsToSupport from a Result; causal Result needs a controlled design or a qualifying Limitation; every decimal in a Result statement must be in that experiment's results or derived values; at least one negative or inconclusive Result per collection. These replace review kinds 2, 3, 5. Test: one failing fixture per rule.

## 4. Paper generation

**F3 (P0, confirmed on pilot draft 4). Tables are wrong.** Rendered offline with `papers.render_table`:
- Metric ignored: `papers.py:41` keys cells by (system, collection, condition). Pilot X1 has nDCG@10 (0.62, 0.41) and recall@100 (0.88, 0.70). The table caption says "nDCG@10" and the cells show 0.880 and 0.700; the nDCG values are gone. Duplicate cells are also accepted and silently overwrite (mock: 0.62 became 0.990).
- Sign label inverted: `study.py:116` stores `b - a`; `papers.py:49` prints "Δ (a − b)". Pilot X2: header "Δ (truncation − sliding)", value +0.140, cells 0.380 and 0.520.
- Wrong column and identical labels: `papers.py:50-51`, `:59-63` render every different-system pair as a row "Δ A − B" in A's column, including pairs that differ in condition. Pilot X5: 16 rows with the same label.
- Explosion: `study.py:104-117` takes all pairs. Pilot X5: 8 results, 28 derived, 12 delta columns plus 16 delta rows. X3: 5 results, 10 delta columns.
- The only table test cannot catch this: `test_papers.py:65` is `== "..." or "Δ" in lines[0]`, and `:67` just asserts both `+0.100` and `-0.100` occur.
- Fix: one table per (experiment, metric); reject duplicate cells in `validate_study`; derive only pairs that differ in exactly one of system/condition, or better, let the study name the contrasts and have Python compute them; label as `b − a`; compute the label from the same pair as the value.
- Test: for each rendered delta, parse the header's two operands, look up both cells in the same table, assert `left − right == value`; assert every result value appears in exactly one cell under a caption naming its metric.

**F4 (P1, confirmed by mock). A planned disagreement is treated as an accident, and the ledger loses evidence.**
- `papers.py:254` adds other papers' propositions (the `about` targets and their relation targets) to `brief["propositions"]`; `annotations.py:235` verifies all of them in the citing paper.
- `annotations.py:165-168` keys judgements by proposition id only, so the citing paper's judgement replaces the owning paper's. Mock: K04 (owned by PaperA, quoted there as full) ended as `changed` with one PaperB quote; the PaperA quote was gone.
- For a deliberate misreading the true proposition comes back `changed`, `annotations.py:222-223` lists it as a problem, and `repair_paper.md:22` says "Fix every listed problem". The `deviations` list (`papers.py:261-263`) is written into the brief and read nowhere. Mock: repair was called with "K04 is changed: ..." and no deviation note.
- The comment at `papers.py:190` ("the writer must not see the truth") does not hold: `ids` still includes the target (`:189`), so `_terms`/`_excerpts` (`:277-306`, `:311`) pull the cited paper's own paragraphs for it, and an accurate claim's chain can add it to BACKGROUND. Mock: truth present in both.
- Optional BACKGROUND becomes mandatory: a background fact the writer skipped is `missing` and triggers repair.
- Fix: verify only own propositions per paper; key ledger knowledge by (paper, proposition) and allow several papers per proposition; for a deviation, verify the attributed statement in the citing paper and the true one in the cited paper, never the true one in the citing paper; pass `deviations` to verify and repair as "intended, do not fix".
- Test: the mock above must give K04 `full` with the PaperA quote, an empty repair list for PaperB, and the overstated claim's own K id `full` in PaperB.

**F13 (P2). Rules that make papers read as generated.**
- Numbers: only integers up to 20, years, and planted values are allowed (`papers.py:89-97`; `write_paper.md:39`). Mock: 100, 512, 25, 32, 1200, 0.05 are rejected, so no corpus sizes, query counts, cut-offs above 20, or hyperparameters. Confirmed.
- The word "proposition" is banned everywhere (`papers.py:15`), awkward for a legal topic. `PRIVATE` misses ids of the form M3, D12, H1, T1, K7, K100 and falsely hits "X5", "V2", "Q10". Confirmed by snippet. Draft 4 statements K27 and K33 contain "H1"-style plan ids that would flow into prose.
- The first paper must have a References section (`:143`) but has nothing to cite; no authors; only in-collection citations. Suspected realism problem.
- `MIN_WORDS = 1200` (`:14`) versus "2500 to 4000 words" in `write_paper.md:33`. `_ask_md` cuts the previous paper at 20,000 chars (`:343`), the same defect as F1 for long papers (the cut removes References first). Suspected.
- `repair_paper.md:23` says "Use only numbers already present in the section", which blocks adding a missing numeric finding. Suspected.
- Fix: let the study carry setup facts (sizes, cut-offs) as typed `ExperimentalCondition` values and allow those; scope the id check to real id patterns from the study; drop the "proposition" ban; give paper A two or three planned fictional prior works; align the word floor; remove the truncation.

**F9 (P1, confirmed by code). Unrepaired papers pass.** `repair_paper` returns the input when no valid repair is found (`papers.py:408`); `annotations.py:246-248` records "unchanged" and moves on. Propositions left `missing`, `changed` or `contradicted` and material unplanned claims only show up as a count (`generate.py:72`); `generate.py:36-38` checks offsets and hashes only. Qualifiers are not protected: a proposition whose scope was dropped is `partial` (`verify_paper.md:20`), which is not a problem status (`annotations.py:15`) and counts as verified (`benchmark.py:15`).
Fix: after the repair rounds, fail the collection (or the paper) when any own proposition is `contradicted`/`changed`, or more than a set share is `missing`, or any material unplanned claim remains; treat `partial` with a dropped scope as a repair target. Write `status: degraded|ok` in the manifest. Test: mocked verify returning `contradicted` makes `generate_collection` raise.

Cross-paper consistency (P2, suspected): nothing compares how two papers describe the same named system or collection, and writers get names without descriptions (F7), so accidental contradictions between papers are likely and undetected.

## 5. Question and gold quality

**F6 (P1, confirmed by code). Gold rests on the plan, not on the page.**
- Ledger `meaning` is the planned statement (`annotations.py:111`), for every status including `partial`.
- Questions and gold both receive it as verified: `benchmark.py:56`, `:218`; `generate_gold.md:3` calls it "verified meanings".
- No call anywhere is given only the quotes and asked whether they entail a meaning. `verify_paper` picks status and quotes in one call for up to 25 propositions (`annotations.py:16`, `:104`); Python checks only that quotes exist (`:99-100`), with no minimum length.
- The gold writer sees quotes plus 300 chars of context (`benchmark.py:202-211`), not the papers, so a caveat stated elsewhere cannot reach `qualifications`. The graph's `qualifies`/`contradicts` edges, which could supply it, are unused.
- Answer keys by code (root `AGENTS.md`): the `citation_fidelity` verdict is written by Haiku and never compared with the stored `fidelity` (no use of `fidelity` in `benchmark.py` or `validation.py`); numeric answers are not derived from `results`/`derived`.
- Fix: (1) one cheap call per (meaning, evidence set) with quotes only, answer entailed / partly / no; keep `full` only if entailed; (2) for `partial`, store what the paper states and use that; (3) add the evidence of `qualifies`/`contradicts` neighbours to the gold pool and require them in `qualifications`; (4) set the fidelity verdict and numeric answers in Python.
- Test: fixture where the paper drops the scope; gold must not contain the scope as a required proposition. Fixture with `fidelity: overstated`; gold verdict must be `contradicted` without any model call.

**F14 (P2, confirmed by snippet unless noted). Filters and gold checks.**

| Item | Evidence | Effect |
|---|---|---|
| "Was X tested" regex | `benchmark.py:98-101` | Rejects "How is the length effect evaluated ...?", "Why were only two lengths examined ...?" |
| Paper-label regex | `benchmark.py:83` | Rejects "... the paper a year later ..."; knows only A-C |
| No yes/no filter | `benchmark.py:67-102` | "Is the length penalty real?" and "Does chunking help? Yes or no?" are kept |
| Category not checked | `benchmark.py:72` | `citation_fidelity` need not involve an AttributedClaim |
| `papers_needed` = union of alternatives | `benchmark.py:194-195` | Either paper alone suffices, yet the question counts as two-paper and `select` prefers it (`:280`): artificial multi-paper |
| Number check too loose | `benchmark.py:155-158` | "1983.59" passes from "2024" and "40.41" |
| Types unchecked | `benchmark.py:264-265` | A string qualification is stored as single characters; `meaning` may be a number |
| Evidence ids not limited to the question's pool | `benchmark.py:186-193` | Prompt rule 1 is not enforced |
| Category is public | `validation.py:17-19` | Tells the system the question type (suspected hint) |
| Prompt | `generate_questions.md:1`, `:34` | "three" hard-coded; one illustration is about retrieval of long documents, the pilot's own topic, against `CONTRACT.md:9` |

Coverage of the wanted question types depends on the study having the matter: with at most one misreading (`study.py:273`), no required negative result, and rival explanations outside the graph, the claim-check, fidelity and uncertainty categories have little to draw on. No unanswerable class exists.
Fix: replace the two regexes with a structural check (question about absence needs a Limitation id) and exact label matching; reject questions whose first word is an auxiliary verb unless the category carries a verdict; compute `papers_needed` as the papers of the smallest sufficient set; validate field types; derive `sufficient_evidence_sets` in Python from one set per required proposition.

## 6. Annotation integrity

| Check | Verdict | Evidence |
|---|---|---|
| Quotes verified verbatim | Yes | `annotations.py:99-100`, `:66-68` |
| Offsets and document ids | Yes for PaperA-Z | `:184-215`. `papers.filename` and `annotations._file` disagree for other ids (`PaperAB`: `paper_a_b.md` vs `paperab.md`), confirmed |
| Stale annotations after edit | Handled inside the run | Re-annotation after each repair (`:250`); sha check (`:187-191`). But `generate.py:36` checks the ledger against the same in-memory text it was built from; no command checks the files on disk |
| Many-to-many aspects and passages | Within a paper yes, across papers no | One span id shared (`:157-163`); cross-paper lost (F4) |
| Joint evidence and alternatives | Yes | `evidence_sets` list of lists (`verify_paper.md:27`) |
| Context / related-but-not-establishing | No | No evidence role; `context` status carries no quotes (`:14`) |
| Similarity treated as entailment | Unchecked | F6 |
| Short or repeated quotes | Weak | First occurrence wins (`:42-44`); no minimum length |

Fix: a `kgbench.check --out DIR` command that reloads public files and re-runs `check_ledger` plus gold id checks; minimum quote length and a uniqueness check; an evidence `role` field (establishes / context). Test: edit one character in a public paper, the command must exit non-zero.

## 7. Verification independence

**F5 (P1, confirmed by mock).** `validation.py:184`: "verifier could not answer" rejects only when the gold already failed its id check. `:198-199`: `partial` and `disagree` are flags. `benchmark.py:271-288` picks by category and paper count only. Mock: reader says not answerable, compare says `answerable: false`, `verdict: disagree` twice, qualifications dropped; the question is kept and selected. `test_benchmark.py:220-227` checks call counts for this path, not the outcome.
Fix: reject on unanswerable; reject on `disagree` after the second attempt unless a separate adjudication call (papers + both answers, no labels) sides with gold; make `select` prefer unflagged questions. Test: the mock must return no kept question.

**F10 (P1, confirmed by code).** `closed_book.md:1` and `:10` tell the model the studies are made up and to write "cannot know without the papers", so the guard against general-knowledge answers will almost never fire, and verdict questions (two or three options) are guessable without it noticing. `confident` is collected (`validation.py:83-89`) and used in no decision. `blind_answer.md:16` asks for an `AMBIGUOUS:` prefix that no code reads.
Fix: closed-book prompt must force a best guess; Python compares verdict labels directly and rejects on a match rate above chance over 3 runs; Python reads the `AMBIGUOUS:` prefix and rejects.

**F15 (P2, confirmed by code).** One compare call returns eight judgements while seeing gold, gold quotes, the reader's answer, the closed-book answer and all other questions (`compare_gold.md:21-24`), against "one coherent task" in `docs/prompt-writing.md:7,11`. `gold_supported` is therefore judged next to the answer it should be independent of. The second attempt gives the reader only the papers named in the gold (`validation.py:149`), which leaks where the answer is. Reader quotes are checked for existence only, never compared with gold spans, so different-but-valid support cannot be detected. Two `locate` functions with different rules (`validation.py:22`, `annotations.py:38`). Same model for writer and checker is a known limit (stated in `report_md`, `validation.py:238`).
Fix: split into (a) entailment of each required proposition from its quotes, (b) per-proposition match of the reader's answer, (c) ambiguity; do duplicates in Python only; keep all papers on the retry; compute span overlap between reader quotes and gold sets and flag "alternative support".

Annotation verifier: it is shown the planned statements (`verify_paper.md:10`), so it confirms the generator's input by design; `find_unplanned` is the only step that looks for what was not planned, and it does not block (F9).

## 8. Engineering and reliability

**F2 (P0, confirmed by replay).** `grow/__main__.py:43-47` caches by model + prompt. Replaying `generate_knowledge` with a cache-only `ask` hit 12 of 12 calls and raised the same error. So "resume" after a failed stage can never succeed until a prompt changes or `calls.jsonl` is deleted. On failure nothing is written: `generate.py:75` saves `calls_log.json` only at the end (the pilot folder has none), and no draft study is kept though six valid ones existed.
Fix: wrap `generate_collection` in try/finally that writes `calls_log.json` and a `failure.json`; save each attempt under `private/attempts/`; add an attempt counter (or a `--fresh` salt) to the cache key for repair rounds; on review failure keep the best draft. Test: mocked failing run leaves `calls_log.json` and `attempts/`; a second run makes at least one new call.

**F8 (P1, confirmed by mock).** `llm.cached` (`llm.py:99-107`) returns any file with the right name. Deleting `study.json` and rerunning rebuilt the study and reused the old `briefs.json`. `README.md:23` claims the opposite. `generate.py:24` overwrites `idea.json` while the cached plan belongs to the old idea; `generate.py:65-66` records current prompt hashes and settings, not those that produced the cached stages; `usage` and `calls` cover the current process only. Writes are not atomic.
Fix: store `{inputs_sha, prompt_versions, settings}` beside each stage and recompute when they differ; record them per stage in the manifest; write via temp file + rename. Test: change one prompt byte, assert that stage and all later ones rerun.

**F16 (P2).**

| Item | Evidence | Status |
|---|---|---|
| A check that raises anything but `ValueError` crashes the run | `llm.py:87-91`; `validate_study` raised `TypeError` on `cites: [{"id": ...}]` (`study.py:166`) | Confirmed |
| `parse_json` fails on a brace in prose before the JSON, and on a fenced block after a JSON string containing backticks | `llm.py:59-66` | Confirmed; costs a retry |
| Infra failure counted as bad gold | `benchmark.py:245-251` catches every `RuntimeError`, including "claude failed 4 times" | Confirmed by code |
| `calls.jsonl` has no stage, prompt name or prompt text | `grow/__main__.py:64` | Confirmed; cost and debugging need a code replay |
| Review calls logged `ok: True` when they found issues | `llm.py:92`, `study.py:301-306` | Confirmed in replay log |
| `cfg.retries` mutated in place | `study.py:326-331` | Confirmed; the nested review inherits 6 tries |
| Study cached twice under one name | `generate.py:27`, `study.py:338` | Confirmed |
| No test for `llm.py` or `generate.py`; no end-to-end mocked run | tests folder | Confirmed |
| Fewer than `n_questions` kept gives no error | `generate.py:47` | Confirmed by code |
| No per-number location map (root `AGENTS.md`, "Paper number traceability") | Tables come from results, but no V-id to offset record; prose numbers are checked for membership only (`papers.py:94`) | Confirmed by code (F17) |

Public/private separation holds in code: public gets papers, `questions.json` (id, category, question) and a README (`generate.py:50-54`); tests assert the blind prompts carry no gold (`test_benchmark.py:169-180`).

## 9. Haiku usage and cost

- All calls go through `cfg.ask` built with `claude-haiku-5-5` (`llm.py:19,39`). No fallback model in code. Two gaps: `KGBENCH_MODEL` accepts any model with no guard, and the cache records the requested model, not the served one (`grow/__main__.py:64`). Fix: assert the name starts with `claude-haiku`; store the CLI's `modelUsage` and fail on any other model (suspected field name; check the CLI JSON once).
- Pilot cost, measured from `calls.jsonl`: 13 calls, 173k input and 196k output tokens for zero output. 140k of the output (72%) was thinking. The six review calls produced 6.6k chars of text from 76.8k output tokens (97% thinking). At Haiku 5.5 list prices this is well under one US dollar, so money is not the problem; the 15 minutes of wall time and the failure are.
- Thinking is on by default for this model and neither `llm.py` nor the CLI call sets an effort level. Checking and classifying calls (review, verify, compare, closed-book) should run at low effort; how to pass that through `claude -p` needs to be looked up (suspected lever).
- Each call writes its whole prompt to a 1-hour cache (165k tokens written, 8k read). Harmless in price; it would start to pay off only if prompts shared a prefix. `blind_answer.md` already puts PAPERS first; `verify_paper.md` and `find_unplanned.md` send the same paper under different first lines, so they cannot share.
- Repeated context (by code): full study to every review round; full paper to verify and find_unplanned after every repair round (up to 6 times per paper); all papers to each of about 6 blind batches plus one more full-paper call per disagreeing question; 28 compare calls each listing all other questions.
- Happy-path estimate from code: about 60 calls per collection (1 plan, 2 study, 3 briefs, 3 papers, 6-9 annotation, 1 questions, 6 gold, 6 blind, 6 closed-book, 28 compare).

Where Python can replace a model call: duplicate detection (already Jaccard; drop `duplicate_of` from compare); fidelity verdicts; numeric answers; `papers_needed` and sufficient sets; review kinds 2, 3, 5 (F11); `needs_multiple_papers` from the smallest covering set.

## 10. External research adoption

`REFERENCES.md:133-139` maps ideas to modules. What the code actually does:

| Source | In code | Only in REFERENCES.md |
|---|---|---|
| MDBench | Knowledge before text; brief before paper (`papers.py:240`) | Relations made by explicit edits; a second call listing all valid answers; fixed order / low temperature; derivation chain beyond `knowledge_ids` |
| EvidenceBench | Knowledge-to-span map with shared spans and alternatives | Inverse index; smallest covering set by code; results-vs-background flag; coverage metric |
| QASA | Evidence then answer | Surface/testing/deep types; trigger sentence; unanswerable class |
| ScholarQABench | Required propositions with evidence ids | Tiers and weights; "The answer should ..." criteria; one judge call per item; rubric built by code |
| SciFact | Three verdicts (`benchmark.py:13`) | Verdict per (claim, paper); contradicted / not-enough-info claims made by coded edits of a true fact; minimal rationale |

Worth adopting, each small: SciFact-style coded edits (flip direction, swap value, drop a condition, ask about an unmeasured variable) to produce claim-check questions with verdicts fixed by code; the quotes-only sufficiency check (F6); per-item judging (F15); smallest covering set for `papers_needed` (F14); an unanswerable class with gold "the papers do not say". Not worth it: importing any of the codebases or datasets.
Fix for the doc: split each "Adopt" list into "implemented" and "planned".

## 11. Prioritized recommendations

| Order | Sev | Do | Done when |
|---|---|---|---|
| 1 | P0 | F1: no truncation; patch-style repair; structured, bounded review that keeps the best draft | Replay fixture test passes; mocked one-issue review changes one proposition only |
| 2 | P0 | F2: save attempts and `calls_log.json` on failure; attempt number in the cache key | Mocked failing run leaves artifacts; rerun makes a new call |
| 3 | P0 | F3: table per metric, named contrasts, correct labels, no duplicate cells | Property test: every delta equals left minus right of its own header |
| 4 | P1 | F4: verify own propositions only; ledger keyed by (paper, proposition); pass deviations as intended | Mock test in section 4 |
| 5 | P1 | F6 + F11: quotes-only entailment call; fidelity verdict and numbers by code; type/status/number rules in Python | Dropped-scope and overstated-claim fixtures |
| 6 | P1 | F5 + F10: reader can reject; closed-book must guess; read `AMBIGUOUS:`; `select` prefers unflagged | Mock test in section 7 |
| 7 | P1 | F7: `competesWith`; relations, designs and descriptions reach the writer; study checked against plan | Mutated-study tests; writer-input test |
| 8 | P1 | F8 + F9: stage files carry input hashes; quality gates fail the run; manifest `status` | Prompt-byte test; contradicted-knowledge test |
| 9 | P2 | F12-F16: plan/knowledge prompt conflict, title check, number realism, filter regexes, split compare, typed exceptions, model guard, `kgbench.check` | One test each as listed |
| 10 | P3 | Low effort for checking calls; stage names in `calls.jsonl`; REFERENCES.md split | Token report per stage in manifest |

Per `AGENTS.md`, every prompt change above needs a new practice run before any test run. Suggested order of practice runs after steps 1-3: study stage alone on the pilot idea (cheap, already has a failing baseline), then one paper, then the full chain.

Scratch files used for the confirmed findings (not part of the repo):
`/tmp/claude-11026/s/139110316904/scratchpad/exp1.py` (pilot replay),
`/tmp/claude-11026/s/139110316904/scratchpad/exp2.py` (tables on pilot drafts),
`/tmp/claude-11026/s/139110316904/scratchpad/exp3.py` and
`/tmp/claude-11026/s/139110316904/scratchpad/exp4.py` (mocked integrity checks).
