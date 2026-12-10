# kgbench generalization audit

Date: 9 Dec 2026. Reviewer: independent, read-only. No production code, prompt or test was changed. No real model
call was made. Scope: `services/paper-factory/src/paperfactory/kgbench/` (short paths below are relative to it).

How to read the marks:

- **confirmed** = I ran it (mocked `cfg.ask`, or replayed the raw Haiku replies of `runs/kgbench/failed_pilot_001`).
- **suspected** = read from code or prompts only; needs a real practice run to prove.
- Severity: P0 broken, P1 serious, P2 important, P3 optional.
- Probe scripts (scratch, not in the repo): `/tmp/claude-11026/s/139110316904/scratchpad/pilot_probe.py`,
  `/tmp/claude-11026/s/139110316904/scratchpad/stress.py`, `/tmp/claude-11026/s/139110316904/scratchpad/ledger_probe.py`,
  `/tmp/claude-11026/s/139110316904/scratchpad/options_probe.py`. Existing unit tests: 44 pass.

## 1. Executive summary

1. **Not hardcoded by keyword, hardcoded by shape.** The code and prompts contain almost no legal-retrieval words
   (two leaked illustrations, section 3 finding G1). But every collection is forced into the shape of the
   development idea: *a finding, two competing explanations of it, experiments that score systems on collections
   with one metric, a limitation that blocks the causal conclusion, later papers that cite earlier ones, and one
   overstated citation.* Ideas with that shape (A, B, mostly E) fit. Ideas without it (C partly, D, F) can only pass
   by inventing content that the idea does not call for.
2. **Nothing has completed yet, in any domain.** The only real run (the home legal idea) died at the study stage
   after 6 tries. Everything after the study stage has never seen real Haiku output. So generalization is
   unproven even for the home idea.
3. **Three defects break every domain, the home one included** (all confirmed): the study repair loop cannot
   converge (F1), result tables print wrong numbers and wrong signs (F2), and the evidence ledger loses the
   original paper's evidence for every cited finding and asks the repair step to undo the planted misreading (F3).
4. **User options are dropped.** `idea.options` reaches only the plan prompt, and the CLI always sends `{}` (F8).
5. A legal pilot that succeeds after fixing F1 would say nothing about generalization. Practice runs on C, D and F
   are the real test.

## 2. Generalization assessment

| Question | Answer |
|---|---|
| Does input text drive the topic? | Yes. Topic words come only from the idea (confirmed: marker words flow plan → study → brief → paper prompt). |
| Does input drive the *kind of research*? | No. Study type is fixed: hypothesis-testing experiments with numeric system scores. |
| Is the legal example itself hardcoded? | Only in 2 prompt illustrations and in the test fixtures. |
| Can a non-experimental collection pass the validators? | Only after coercion: fake Hypotheses, taxonomies labelled "system"/"method", definitions labelled "Method" (confirmed, idea F). |
| Would the papers adapt their structure? | Validator: yes (any 6 sections). Prompt: no, it lists one experimental outline for all (suspected effect). |
| Can questions and gold be qualitative? | Yes. Gold shape is free text plus evidence sets; a no-number gold passed (confirmed). Question filters wrongly reject several natural questions (confirmed). |

Verdict: **a generator for "competing-explanation experiment" collections on any topic, not a generator for
arbitrary research ideas.**

## 3. Concrete findings

Each finding: what happens now / why it is a problem / an idea that exposes it / smallest fix.

### Breaks every domain

**F1 (P0, confirmed). The study stage cannot converge.**
- Now: (a) `llm.py:95` cuts the model's previous answer to 12,000 characters in the repair prompt. Pilot study
  replies are 21,040–23,336 characters, so every repair sees about half of its own answer as broken JSON and
  rewrites the rest from nothing. Mock test: a 30,025-char reply shows 12,000 chars, invalid JSON. Pilot token
  counts agree (repair prompts 12.2–12.6k tokens; a full previous answer would give about 15k).
  (b) `study.py:322` treats *any* reviewer remark as a failure. The Haiku reviewer returned 6, 2, 3, 2, 4, 4
  issues in the 6 rounds, new ones each time. (c) Two rules fight: `prompts/generate_knowledge.md:47-48` demands a
  limitation that blocks the causal conclusion, the plan's `contribution` says the paper "isolates" the effect,
  and `prompts/review_study.md:11` then reports a same-paper contradiction (final pilot issues K09 and K20).
  (d) The reviewer applied rule 6 (`review_study.md:18`) per paper and per claim ("PaperB: no competing hypothesis
  is stated"), so Hypotheses grew 4 → 7 across rounds.
- Problem: 0 collections produced. Any 3-paper study is over 12,000 characters, so this is domain-independent.
- Exposed by: every idea, the home idea included.
- Fix: send the whole previous answer; make the review advisory after one repair round (keep remaining issues in
  the manifest); drop review rule 6 (Python already checks it); let the knowledge step rewrite `contribution`.

**F2 (P0, confirmed on the pilot's real study data). Result tables are wrong.**
- Now: (a) `papers.py:41` keys a table cell by system + collection + condition, not metric. Pilot experiment X1
  has nDCG@10 and recall@100 (all 6 attempts). The table caption says nDCG@10 but the cells show the recall values
  0.880 / 0.700; the nDCG values 0.62 / 0.41 are gone. (b) `study.py:116` computes `later − earlier`, while
  `papers.py:49,51` label the column `earlier − later`. Pilot table: "Δ (1k − 30k)" shows −0.210; true value +0.21.
  (c) `study.py:104-117` makes a difference for every pair: 21 results gave 42 differences (attempt 3), many
  between cells that differ in both system and condition; headers repeat (8 rows named the same in probe C).
- Problem: published numbers do not match their source (breaks the repo's own traceability rule); the writer,
  verifier and gold then build on wrong numbers.
- Exposed by: any experiment with two metrics or a sweep (A, B, C, E).
- Fix: one table per experiment and metric; label and value in the same direction; differences only for pairs
  that differ in exactly one thing.

**F3 (P0, confirmed by mock). The ledger loses the original evidence for cited findings and fights the planted misreading.**
- Now: `papers.py:189` adds the *target* of every attributed claim to the citing paper's brief (also for a
  deliberate deviation). `annotations.py:235` verifies the citing paper against it. `annotations.py:165-168`
  stores judgements by proposition id only, so the citing paper's judgement overwrites the owner paper's.
  Mock result: true finding K01 of PaperA ends as `missing` with no evidence, is not offered to the question
  writer, and the repair step is told "K01 is missing: <the truth the writer was deliberately not shown>".
- Problem: citation-fidelity questions cannot cite the original evidence, and repair is asked to undo the
  misreading. Every collection is affected because every citing paper must have an attributed claim.
- Fix: key judgements by (paper, proposition); only the owner paper's judgement sets status and evidence; do not
  count foreign propositions as repair problems.

### Generalization

**F4 (P1, confirmed). A causal "two competing hypotheses + blocking limitation" story is mandatory.**
- Now: `study.py:275-278` (at least 2 Hypothesis, at least 1 Limitation); `study.py:75-77` (plan needs at least one
  hypothesis; the error text says "hypotheses need unique ids"); `prompts/plan_study.md:14`;
  `prompts/generate_knowledge.md:47-50`; `prompts/review_study.md:12-13,18`; `prompts/find_unplanned.md:21`;
  `prompts/generate_brief.md:2,30` ("competing explanations").
- Problem: this is the exact form of the dev idea ("because of length or because of distribution?"). Work that
  defines, builds, describes or criticises has no competing causal explanations.
- Exposed by: F. An honest taxonomy study fails with "need at least two (competing) Hypotheses" and passes once
  two filler hypotheses are added. D: competing *definitions* must be filed as Hypotheses; `write_paper.md:37`
  then makes the paper say "we hypothesise" about a definition.
- Fix: ask for "at least one open point between or inside the papers (competing explanations, definitions,
  results, or methods)"; check that as "2 Hypotheses OR a contradicts/qualifies link across papers".

**F5 (P1, confirmed). Experiments and results only fit system-on-collection scoring.**
- Now: entity kinds `method|system|collection|metric` (`study.py:26,171`); a result must name a system, a
  collection and a metric and be one finite number (`study.py:236-248`); table header is the literal "System"
  (`papers.py:53`), caption "<metric> for each system on <collections>" (`papers.py:79`);
  `ontology/ontology.ttl:10-12`; `prompts/plan_study.md:22` asks for 1–2 experiments in every paper.
- Problem: no place for annotator groups, guidelines, taxonomies, counts without a system, label distributions,
  pairwise agreement, units, uncertainty, or word-valued outcomes.
- Exposed by: C and F. Rejected in tests: entity kinds "taxonomy" and "annotator_group", a result without a
  system, a result valued "moderate". After coercion the table reads "| System | AmbiQ query sample |" with the
  row "Facet taxonomy" and the caption "Krippendorff alpha for each system".
- Even the home idea does not fit: 1 system entity; the varied thing (encoding method) is pushed into free-text
  `condition` strings (pilot X1, X2, X5).
- Fix: section 9, fix 4.

**F6 (P1, confirmed). Closed word lists miss common research content.**
- Now: types `study.py:19-20`, relations `:21`, status `:22`, paper kinds `:24`. Rejected in tests: types
  Definition, Contribution, Recommendation, ResearchQuestion, Resource; statuses proposed, defined, established,
  refuted, not_replicated, inconclusive; relations replicates, failsToReplicate, defines, isAlternativeTo; paper
  kinds resource, comparison.
- Problem: `status` has 4 values meant for claims, but Method, Objective and Motivation need one too
  (`generate_knowledge.md:33-34`). Pilot: a motivation got "uncertain", an objective "tested". The brief then
  says "present hypothesised or uncertain items as such" (`papers.py:250`), so plain background gets hedged.
- Exposed by: D (definitions), F (resource), E (failed replication has no relation; `review_study.md:16` also
  forbids `contradicts` for mere lack of support), ethics or position papers (should-claims).
- Fix: section 9, fix 5.

**F7 (P1, confirmed). The id filters ban ordinary domain words.**
- Now: `papers.py:15` bans the word "proposition" in any form and tokens like `K12`, `V1`, `X1`, `Q10`, in briefs
  (`papers.py:231`) and papers (`:133`). `benchmark.py:83` bans `[KEHXVD]` + digits and "paper a/b/c", case-blind.
- Problem / exposed by: D. A brief that says "propositions" raised
  `RuntimeError: briefs/generate_brief failed after 3 tries` — the pipeline stops. Paper text with
  "propositional", "K12 students", "area V1" fails. Rejected questions: "Is the second paper a fair account of…"
  (reads as "paper a"), "…the BM25 k1 setting…", "Does the E5 encoder…", "…support H1…".
- Fix: build the filter from the ids that exist in this study (exact, case-sensitive); drop the word ban.

**F8 (P1, confirmed). User options do not survive.**
- Now: `generate.py:89` always passes `{"options": {}}`; there is no CLI flag. Options appear only in
  `plan_study.md:25`. Mock trace with three marker options: present in the plan prompt, absent from the knowledge,
  review, brief, paper and question prompts. `plan.question_opportunities` is never read after the study stage.
- Problem: wishes about paper style, question types or "no numeric results" cannot take effect; no check looks at them.
- Fix: `--options` flag; pass a short REQUIREMENTS block to the brief, paper and question prompts.

**F9 (P2, part confirmed). Paper writing is tuned to experimental papers.**
- Now: `write_paper.md:33` lists one outline (… Methodology, Experimental Setup, Results …) for all non-synthesis
  papers; `:37` fixed hedging phrases; `:39` forbids sample sizes, dataset sizes and percentages unless planned;
  `papers.py:94` rejects every unplanned integer above 20; `papers.py:147` needs 6 sections; one length for all.
- Confirmed: natural dataset-paper sentences ("a pilot on 25 queries", "412 queries", "37 %", "p < 0.05") fail the
  number check. A 5-section short paper fails. A 6-section resource outline passes.
- Suspected: Haiku will copy the listed outline for a taxonomy or critique paper.
- Exposed by: F (dataset statistics are the content), C (participant counts), B ("the 200 most frequent words").
- Fix: let the brief choose an outline per paper; let the study carry plain facts (counts) that become allowed numbers.

**F10 (P2, confirmed). The "was X tested" filter removes normal method questions and builds a shortcut.**
- Now: `benchmark.py:98-101` rejects any question with is/are/was/did … tested/evaluated/examined/investigated
  unless it targets a Limitation or an uncertain item.
- Confirmed rejects: "How was agreement between assessors evaluated under the revised guideline?", "Which
  hypothesis is tested by the position experiment…?".
- Problem: every surviving question of that form has the answer "no / left open". A system can learn that.
- Fix: apply the rule only to yes/no questions that start with was/were/did/has; or leave it to blind validation.

**F11 (P2, confirmed in pilot / part suspected). Repeated story pattern.**
- Exactly one misreading in 6 of 6 pilot attempts, always "overstated", in PaperC 4 times and PaperB 2 times
  (`study.py:273-274`, `generate_knowledge.md:44-45` "at most one" acts as "exactly one").
- Pilot plan kinds original / ablation / synthesis; the plan illustration is original / critique / synthesis
  (`plan_study.md:41-42`). The "synthesis" paper runs its own experiment, yet the kind relaxes its checks
  (`papers.py:143-147`). One sample only, so imitation is suspected, not proven.
- `prompts/generate_questions.md:16-23` fixes a category mix with numeric and citation-fidelity slots;
  `:27` names papers "the original study / the later replication / the survey".
- Fix: let the plan choose how many misreadings (0–2) and of which kind; drop the kind triad from the illustration.

**F12 (P2, confirmed). Reproduction studies lose their key number and cannot share a year.**
- Now: differences exist only inside one experiment (`study.py:109`). Original 0.71 vs re-implementation 0.64 in
  two papers gives no derived value. `study.py:168,223` and `:90-92` need a strictly earlier year for any citation.
  Plan relation kinds (replicates, critiques, competes) are not stored in the study; only `cites` is.
- Exposed by: E.
- Fix: let the model name pairs to compare (`compare: [["V1","V3"]]`), Python computes; allow same-year cites
  when the plan order says later.

### Smaller

**G1 (P3, confirmed). Dev-idea leaks in illustrations.** `prompts/generate_questions.md:34` ("…original
representation method disadvantage documents with localized relevance?"), `:36` ("…the same collection?"),
`prompts/blind_answer.md:19` ("truncates … 512 tokens"). This breaks the rule in `CONTRACT.md:9-10`. Test
fixtures are all retrieval-shaped (`tests/kgbench/test_benchmark.py:73-83`, `test_papers.py:18-36`), so no test
covers another study type.

**G2 (P3, confirmed).** "three papers" is fixed in `generate_questions.md:1`, `benchmark.py:83` (`[A-C]`),
`CONTRACT.md:47`, although `--papers` is a setting.

**G3 (P3, confirmed).** `study.ttl` is called canonical but is only written (`study.py:339`, `generate.py:56`);
the pipeline runs on the cached JSON. `llm.py:15` imports the caller from the old `paperfactory.grow.__main__`
(the only import from an older pipeline).

## 4. Hardcoding inventory

Classes: NI necessary invariant · CD configurable default · IE illustrative example · DB domain-specific bias · CH critical hardcoding.

| # | Instance | Where | Class | Status |
|---|---|---|---|---|
| 1 | Ids, public/private split, quote offsets, hashes, evidence-id checks | `annotations.py:184-215`, `benchmark.py:161-199` | NI | confirmed |
| 2 | Numbers in text must come from planned material | `papers.py:89-104` | NI (too narrow, see F9) | confirmed |
| 3 | At least 2 competing Hypotheses | `study.py:275-276`, `generate_knowledge.md:47` | CH | confirmed |
| 4 | Limitation must block a *causal* conclusion | `generate_knowledge.md:47-48`, `review_study.md:18` | CH | confirmed (pilot) |
| 5 | Plan needs hypotheses and 1–2 experiments per paper | `study.py:75-77`, `plan_study.md:14,22` | CH | confirmed / prompt part suspected |
| 6 | Entity kinds method, system, collection, metric | `study.py:26`, `CONTRACT.md:26` | DB | confirmed |
| 7 | Result = system × collection × condition × metric → one float | `study.py:236-248`, `ontology.ttl:12` | CH | confirmed |
| 8 | Table header "System", caption "for each system" | `papers.py:53,79` | DB | confirmed |
| 9 | One metric per experiment table | `papers.py:41,76` | CH (wrong numbers) | confirmed |
| 10 | Derived = pairwise difference inside one experiment | `study.py:104-117` | DB | confirmed |
| 11 | 11 proposition types, 4 statuses, 8 relations | `study.py:19-22` | DB | confirmed |
| 12 | 7 paper kinds | `study.py:24` | CD | confirmed |
| 13 | Every citing paper has an attributed claim; at least 1 accurate | `study.py:268-272` | CD | confirmed |
| 14 | At most 1 misreading (in practice exactly 1, "overstated") | `study.py:273-274`, `generate_knowledge.md:44-45` | CD, repetitive | confirmed (6/6) |
| 15 | Citations need a strictly earlier year; papers oldest first | `study.py:73-74,90-92,168` | CD | confirmed |
| 16 | 6–20 propositions per paper | `study.py:27` | CD | confirmed |
| 17 | Fixed experimental outline in the writer prompt | `write_paper.md:33` | DB | suspected |
| 18 | At least 6 sections, Abstract + Introduction + References, 1200 words | `papers.py:14,143-150` | CD | confirmed |
| 19 | "we hypothesise" / "we observe" wording | `write_paper.md:37` | DB | suspected |
| 20 | Ban on the word "proposition" and K12 / V1 / X1-like tokens | `papers.py:15` | CH for D | confirmed |
| 21 | Question id filter, case-blind (k1, E5, H1, "paper a") | `benchmark.py:83` | DB | confirmed |
| 22 | "was X tested" needs a limitation | `benchmark.py:98-101`, `generate_questions.md:30` | DB | confirmed |
| 23 | 8 categories with weights and "about N" guide | `benchmark.py:9-12`, `generate_questions.md:16-23` | CD | confirmed (empty categories are tolerated) |
| 24 | Verdict only for claim and citation questions | `benchmark.py:170-174` | NI | confirmed |
| 25 | Mulch, drug, cache, batch-size illustrations | prompts | IE | fine |
| 26 | "localized relevance", "same collection", "512 tokens" illustrations | `generate_questions.md:34,36`, `blind_answer.md:19` | DB (leak) | confirmed |
| 27 | "three papers", `[A-C]` | `generate_questions.md:1`, `benchmark.py:83` | CD | confirmed |
| 28 | Zero-issue reviewer gate; 12,000-char repair cut | `study.py:322`, `llm.py:95` | CH (blocks all) | confirmed |
| 29 | Options only in the plan prompt; CLI sends `{}` | `generate.py:89`, `plan_study.md:25` | CH for user wishes | confirmed |

Looked for and **not found**: exactly two systems; a required performance gain; the third paper must misrepresent
(B or C in the pilot); numeric questions required; cross-paper questions forced to be experiment comparisons;
experiments or results required by Python (zero of each passes `validate_study`).

## 5. Stress-test results

Tested = validators, table code and filters run on hand-written data or replayed pilot replies. Inferred = prompt reading.

| Idea | Schema | Ontology | Prompts give a fitting scenario? (inferred) | Paper structure | Qualitative questions / gold | What breaks or bends |
|---|---|---|---|---|---|---|
| **A** legal dense retrieval | Fits. Tested on 6 real Haiku studies: all pass Python checks | Fits | Yes (home case) | Fits | Fits | F1 kills the run. F2: X1 table shows recall under an nDCG caption, Δ signs flipped. 1 system only; the method varied sits in `condition` text |
| **B** authorship verification, style vs topic | Fits (verifiers, corpora, topic-masked conditions, one metric) | Fits | Yes: two competing explanations is the native form | Fits | Fits | Same F1–F3. Feature-set sizes ("200 most frequent words") fail the number rule unless planned. Not run separately; same shape as A |
| **C** assessor disagreement, guidelines | Bends. Guidelines must be "method" or "system"; assessor groups become condition text | No group, guideline or pairwise agreement; no label distributions | Partly: hypotheses fit (ambiguity vs guideline wording); experiments will be cast as system scoring | Table says "System" for guidelines | Fits; "How was agreement evaluated…" is rejected (F10) | Tested: two metrics collide (0.27 label share replaced 0.41 alpha); 9 results → 12 differences with repeated headers; "moderate" and results without a system rejected |
| **D** argument mining, competing definitions | Bends. Definitions must be Method, Assumption or Hypothesis | No Definition type; no "alternative to" relation | Poor: rule 4 wants explanations of a finding and a causal limitation | "we hypothesise" for definitions | Gold fits | Tested: the word "proposition" stops the brief stage with RuntimeError and fails paper checks. The reviewer will keep asking for a causal limitation (inferred from the pilot) |
| **E** two implementations disagree | Mostly fits (kind "replication", `contradicts`) | No "fails to replicate" or null-result status | Good | Fits | Fits | Tested: no original-vs-reimplementation difference is derived; same-year citing paper rejected; Δ sign flipped ("Impl-Orig − Baseline" shows −0.050 for 0.71 vs 0.66) |
| **F** taxonomies, no system experiment | Does not fit honestly | No Definition, Contribution or Resource; no count facts | Poor: the plan must hold hypotheses and 1–2 experiments per paper | Validator accepts a resource outline; the prompt pushes Experimental Setup / Results | Gold fits; "Is the second paper a fair account…" rejected (F7) | Tested: natural plan has 4 failures (3 kinds, no hypotheses); natural study 12+ failures; honest coerced study fails on "two Hypotheses"; passes with 2 filler hypotheses; zero experiments passes; dataset statistics in prose rejected |

Not tested for any idea: what Haiku really writes when the idea does not fit. It may quietly invent hypotheses and
"systems". That would pass every check and still be a distorted corpus.

## 6. Ontology and schema limitations (concrete gaps only)

| Research content | Gap | Where |
|---|---|---|
| Definitions, constructs, taxonomy categories (D, F) | No type; filed as Method or Hypothesis | `ontology.ttl:16-26` |
| Built things: dataset, taxonomy, guideline, tool (F) | No Contribution or Resource type; no entity kind for them | `study.py:19-26` |
| Should-claims: ethics, method criticism | No Recommendation type; a critique is only a paper kind | `study.py:19-24` |
| Research questions without a predicted answer | Only Hypothesis | same |
| Negative, null or inconclusive findings; failed replication (E) | No status or relation for it; `contradicts` is ruled out for lack of support | `study.py:21-22`, `review_study.md:16` |
| Status of non-claims (method, aim, motivation, definition) | Must pick tested / hypothesised / inferred / uncertain | `generate_knowledge.md:33-34` |
| Human studies: annotator or participant groups, guidelines, instruments (C) | No entity kind; no measurement about a pair | `study.py:26,236-248` |
| Counts and dataset statistics (F) | A result needs system + collection + metric | `study.py:240-242` |
| Word-valued or ordinal outcomes, label distributions, themes | `value` must be one finite number | `study.py:247` |
| Units, spread, significance, sample size | No field; the writer may not add them | `CONTRACT.md:34`, `write_paper.md:39` |
| Designs with several factors | One free-text `condition` per result; one metric per experiment | `CONTRACT.md:27,34` |
| Cross-paper comparison numbers (E) | Differences only inside one experiment | `study.py:109` |
| How papers relate (replicates, critiques, competes) | Dropped after the plan; only `cites` is stored | `study.py:374-378` |
| Papers of the same year that react to each other | Not allowed | `study.py:168` |

Not gaps: qualitative observations and limitations (free-text propositions work), zero experiments, zero results,
attributed claims with accurate / overstated / inaccurate.

## 7. Prompt biases

| Prompt | Bias | Line | Risk |
|---|---|---|---|
| plan_study | "Two or more competing or complementary hypotheses"; "One or two experiments per paper"; no slot for study type, method or data kind | 14, 22 | Every idea becomes hypothesis-testing experiments |
| plan_study | Illustration original / critique / synthesis | 41-42 | Kind triad copied (pilot: third paper "synthesis" though experimental) |
| plan_study | Options: one line, no output field | 25 | Wishes vanish after this step |
| generate_knowledge | Entity and result schema shown as the only form | 13-15, 23-24 | Human or dataset work is cast as systems |
| generate_knowledge | "competing Hypotheses (different explanations of the same finding)"; "Limitation that stops a causal conclusion (confounded comparison, missing control)" | 47-48 | Same story skeleton each time; fights the plan (F1) |
| generate_knowledge | "at most one … deliberate misreading, for example turning may into does" | 44-45 | Always one "overstated" claim (6/6) |
| generate_knowledge | Status rules written for claims only | 29-36 | Odd statuses on aims and methods |
| review_study | 4 of 6 issue kinds are about causation and hypotheses; rule 6 repeats the template | 12-18 | Non-causal studies can never be clean |
| generate_brief | "competing explanations a careful author would discuss" | 2, 30 | Mild (0 allowed) |
| write_paper | One "typical" outline; fixed hedging verbs; "tables"; 2500–4000 words for all | 33, 37 | Same structure and voice in every paper |
| write_paper | No sample sizes, dataset sizes or percentages | 39 | Papers without N; dataset papers without statistics |
| find_unplanned | "causal explanation of this study's own results" counts as material | 21 | Fine for experiments; examples and category definitions in qualitative papers may be flagged (suspected) |
| generate_questions | Category mix with "about N"; paper nicknames original / replication / survey; dev-idea illustrations | 16-23, 27, 34-36 | Question phrasing copied across collections |
| blind_answer | Illustration about truncating long inputs | 19 | Small |
| verify_paper, generate_gold, compare_gold, closed_book, repair_paper | Neutral | – | None found |

Freedom check: topic and concepts free. Methodology, kind of evidence, presentation and question mix are not free.
Findings and limitations are free inside the causal template.

## 8. Prioritized recommendations

1. **P0** Fix F1, F2, F3 first. No practice run can finish or be trusted before that.
2. **P1** Replace the mandatory causal template (F4) with "an open point between papers"; drop review rule 6.
3. **P1** Make the measurement shape generic (F5) and add the few missing types, statuses and kinds (F6).
4. **P1** Build id filters from real ids; remove the word ban (F7).
5. **P1** Carry options and the plan's problem line to the brief, paper and question prompts; add `--options` (F8).
6. **P2** Outline per paper from the brief; allow planned count facts; loosen the "was X tested" rule (F9, F10).
7. **P2** Let the plan set the number and kind of misreadings; allow planned cross-experiment comparisons (F11, F12).
8. **P3** Swap the leaked illustrations; add non-retrieval fixtures (C, D, F shaped) to the unit tests (G1).
9. **Process** After the prompt changes, do practice runs on C, D and F before the legal idea (repo rule: a prompt
   change needs a new practice run). Judge by reading the study for invented hypotheses and fake "systems".

## 9. Minimal proposed fixes

| Fix | Change | Size |
|---|---|---|
| 1 | `llm.py:95`: send the full previous reply (or cap near 60k). `papers.py:343` already uses 20,000; raise as well | 1 line |
| 2 | `study.py:318-325`: review at most twice; if Python-valid and issues remain, accept and store the issues in the manifest. Remove rule 6 from `review_study.md`; tell the reviewer not to judge `contribution` | ~10 lines + prompt |
| 3 | `annotations.py:165-168`: skip a judgement when the proposition's `paper` differs from the judging paper (keep it under `restated_in`); `_problems`: ignore foreign propositions | ~8 lines |
| 4 | Tables: group by metric in `_tables` (one table per experiment and metric); header = shared `kind` of the row entities, fallback "Item"; caption "for each <kind>"; make `papers.py:49,51` match `study.py:116`; `compute_derived`: only pairs that differ in exactly one of system / condition | ~25 lines |
| 5 | Schema: entity `kind` free text with a suggested list (add participant_group, instrument, resource); result `system` and `collection` may be null; add types Definition, Contribution, Recommendation; statuses `stated` and `not_supported`; relations `replicates` and `alternativeTo`; paper kinds resource, position, user_study. Update `ontology.ttl` (the test `test_ontology_matches_types` guards it) | lists + ttl + prompt lines |
| 6 | `study.py:275-276` → "at least 2 Hypotheses OR at least one contradicts/qualifies link between propositions of different papers OR two `alternativeTo` Definitions"; plan: allow empty `hypotheses` when `open_points` is given; reword `generate_knowledge.md:47-48` and `plan_study.md:14,22` ("experiments or other studies, if the paper has any") | ~10 lines + prompts |
| 7 | `papers.py:15`, `benchmark.py:83`: build the regex from the study's real ids and paper ids, case-sensitive; delete `(?i:proposition)` and the three prompt mentions | ~10 lines |
| 8 | `generate.py`: `--options` (JSON); add `requirements` (options + plan problem) to the `generate_brief`, `write_paper` and `generate_questions` prompts | ~15 lines + prompts |
| 9 | `generate_brief` returns `sections` (5–10 headings that fit this paper); `check_paper` checks those instead of "at least 6"; `write_paper.md:33` uses them | ~15 lines + prompts |
| 10 | `benchmark.py:98`: anchor to yes/no form (`^(was|were|did|has|have)\b`) | 1 line |
| 11 | Replace `generate_questions.md:34-36` and `blind_answer.md:19` with illustrations from an unrelated field; say "the papers" instead of "three" | prompt text |

No new module, no pack system and no per-domain configuration is needed for any of these.

## 10. Remaining uncertainties

- **No real output beyond the study stage exists.** Sections 5 and 7 on briefs, papers, questions and gold are
  validator tests plus prompt reading. Real Haiku behaviour there is unknown.
- **Imitation claims rest on one idea** (1 plan, 6 study attempts): the kind triad, "one overstated claim", copied
  outlines and copied question phrasing are suspected until several different ideas are run.
- **Unknown how Haiku coerces C, D and F.** It may refuse, fail the checks, or (most likely) invent hypotheses and
  "systems" and pass. The last case is the dangerous one, because no check notices it.
- **F1 root cause share.** The cut previous answer, the zero-issue gate and the rule conflict are each confirmed;
  which one alone would have let the pilot pass is not known.
- **F3 with real verifier output.** The mock returned "missing"; real Haiku may return "changed" or "full" with a
  quote from the citing paper. In each case the original paper's evidence is replaced or dropped.
- I did not check cost, speed, or the blind-validation logic for correctness beyond what is listed.
