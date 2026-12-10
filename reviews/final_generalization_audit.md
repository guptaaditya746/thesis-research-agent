# kgbench final generalization and hardcoding audit

Date: 9 Dec 2026, snapshot 18:52 CET. Reviewer: independent, read-only. Nothing was edited except this file.
No model call was made. Scope: `services/paper-factory/src/paperfactory/kgbench/` (short paths below are relative
to it) and `runs/kgbench/`.

How to read this file:

- **confirmed** = seen in a run artifact, or reproduced with a deterministic probe (Python checks only, hand-made
  inputs). Probe script: `/tmp/claude-11026/s/139110316904/scratchpad/final_gen/probe1.py`.
- **suspected** = read from code or prompts; needs a real practice run to prove.
- Severity: P0 broken pipeline or invalid benchmark, P1 serious defect, P2 important but not invalidating, P3 optional.
- **The code changed while I was reading it.** `study.py`, `papers.py`, `baseline.py` (18:49), `generate.py`,
  `audit.py` and both baseline prompts (18:50) were edited during the audit. Line numbers are as of 18:52; each
  citation also names the function or constant, so it can be found after further edits.

## 1. Verdict

1. **By design the system is now general. By evidence it is not yet a working generator for any idea.** The
   schema no longer forces a causal or experimental story (the main finding of the earlier
   `reviews/generalization_audit.md` is fixed). But no knowledge-guided run has ever finished, for either
   development idea. The claim "the same architecture supports different scientific ideas" has zero end-to-end
   evidence.
2. **The parts that do work were tuned on one example.** Every completed downstream run of kgbench uses the
   hand-curated taxonomy fixture. Words from that fixture now sit in prompts and in one regex.
3. **Three deterministic dead ends exist for ideas outside the two development examples** (survey-first
   collections, fields whose terms look like ids, promises the contract cannot recognise). All three are
   reproduced by probe.
4. Counts: **P0: 1, P1: 5, P2: 9, P3: 5.**

## 2. What has actually run (confirmed)

Source: every `runs/kgbench/**/private/manifest.json` and `calls_log.json`.

| Run | Idea | Path | Result |
|---|---|---|---|
| `pilot_a_legal` (13:23) | legal dense retrieval | full kgbench | failed at ledger |
| `pilot_a_legal_r3` (18:09) | same | full kgbench, resumed study | **failed at study**: `KeyError: 'target'` (`runs/kgbench/pilot_a_legal_r3.log`) |
| `pilot_b_taxonomy` (13:23) | search-intent taxonomy | full kgbench | failed at ledger |
| `pilot_b_taxonomy_r2` … `_r5` (14:53–18:15) | same | full kgbench, resumed study | **failed at study, 5 times**; r5: "6 blocking issues remain after 3 rounds; not removable" |
| `curated_fixture_b/run1` | hand-curated copy of pilot B | ledger + downstream | failed at ledger (15 problems, `run1/private/failure_details.json`) |
| `curated_fixture_b/run2` … `run4` | same fixture | **downstream only, ledger skipped** | ok, 15–20 questions kept |
| `curated_fixture_b/questions_practice_v2`, `_v3` | same fixture | question + gold calls only | 26 and 19 gold entries |
| `baseline_practice_001` | review credibility | **paper-first baseline, no study, no ledger** | ok, 20 kept, 4 in review queue |

Three facts follow.

- Stage `study` has not passed since round 1. Stage `ledger` has **never** passed on Haiku-written papers
  (0 of 3 tries). Stages `candidates`/`gold` of the default path have never been reached.
- Both plans were written once, at 13:00, by an older prompt (`plan_study` version `f892ad4dd1`). All later
  rounds reused them through `add_promises` (`study.migrate_plan`, `study.py:266`) and resumed the round-1
  knowledge (`_Build.start`, `study.py:976-983`).
- These **current** prompt versions have never been sent to Haiku in any run: `plan_study`,
  `generate_knowledge`, `write_paper`, `_policy`, `classify_claims`, `generate_questions`, `generate_gold`.
  `questions_from_papers` and `gold_from_passages` (18:22) ran once, on the taxonomy fixture only.

## 3. Findings

Each finding: what happens / evidence / who feels it / smallest fix.

### P0

**G1 (P0, confirmed). The generator has never produced a collection, and both development ideas currently stop at the study stage.**
- Evidence: table above. Pilot A r3: the plan promises `measured` in all three papers, the resumed study has 0
  measurements and 0 Results (`pilot_a_legal_r3/private/study_repair/v0.json`: 10 blocking requirement
  issues); the one repair call returned 2 ops, none a measurement (`ops_1.json`), then the run crashed.
  Pilot B r5: after a one-proposition edit, a scoped review reported six requirements as absent although the
  study met them (my replay of `study.contract` on `study_repair/v2.json`: every promise `met: True`, 15 PaperB
  propositions, 4 measurements; the reviewer wrote "the only PaperB item is K19").
- Status: `review_items` was changed at 18:49 to show the reviewer all items of a paper (`study.py:765-770`).
  That targets the pilot B cause. It has not been run. The pilot A cause (repair must add designs, entities,
  measurements and Results for three papers through one ops call) is untouched.
- Who feels it: anyone who runs `generate --idea`. Nothing can be said about generalization until one idea
  finishes, and a pass on A or B alone would still say nothing about other ideas.
- Fix: finish A and B, then run one idea of a different kind (section 5) before any further prompt tuning.

### P1

**G2 (P1, confirmed). The paper integrity gate (ledger) is unproven, and its current prompts were never run.**
- Evidence: 3 failures in 3 tries. The conceptual paper set failed hardest: fixture run1 lists 2 new
  commitments in PaperA and 13 problems in PaperC, seven of them plain descriptions of the cited papers
  flagged as "new_commitment" (`curated_fixture_b/run1/private/failure_details.json`). `_policy.md`,
  `classify_claims.md` and `write_paper.md` were rewritten at 15:58; no run has used them. Fixture runs 2–4 hold
  only the stages `qf_candidates`, `qf_gold` and `validated` (`run4/private/stages/`): `generate_downstream`
  has no annotation step (`generate.py:276`).
- This also breaks the repo rule "a prompt change needs a new practice run before any test run" (`AGENTS.md:5-6`)
  for 7 prompts (section 2).
- Who feels it: conceptual and argument-style ideas most. `_policy.md:14` calls any definition that is not in
  the knowledge a new commitment, and conceptual prose is made of auxiliary definitions.
- Fix: one practice run of ledger alone on the curated fixture with the current prompts; read every flagged claim.

**G3 (P1, confirmed by probe). Private-id guards reject ordinary scientific terms.** Two mechanisms.
- (a) Real ids are short tokens. Every study has `N1…`, `X1…`, `V1…`, `D1…` (`study.py:95`, `ID`).
  `check_paper` rejects any paper that prints one (`papers.py:259-262`); `_check_leaks` blocks a study whose
  entity name contains one (`study.py:582-594`); `private_id_hits` rejects such a question (`benchmark.py:90-92`).
  Probe: "area V1", "sleep stage N1", "D1 receptor" → `internal ids printed in the text: N1, V1, V2`; entity
  "area V1 neurons" → blocking `leak` issue.
- (b) Generic regexes, not this study's ids. `PUBLIC_IDS` (`validation.py:480`) holds `P\d{3}`, `E\d{3}`,
  `K\d{2}`, `Paper[A-Z]`. `check_public` runs at the very end and raises (`generate.py:329`). Probe: questions
  containing "P300", "P450", "E171", "K12" or "K40" each fail the whole run after all tokens are spent. The same
  pattern drops a rewritten question (`benchmark.py:572`, `_review_problems`).
- Who feels it: neuroscience, sleep research, pharmacology, food chemistry, education, isotope dating. Not the
  two development ideas, so no pilot can show it.
- Fix: ids that cannot be words (for example `ent_01`, `meas_01`); in `check_public` use the run's real ids, as
  `private_ids` already does.

**G4 (P1, confirmed by probe). Some plans pass `check_plan` and can never pass the study stage.**
- (a) Survey first. A plan whose oldest paper promises `synthesis` passes `check_plan`. The contract needs
  AttributedClaims (`study.py:544-550`); the oldest paper cites nothing, so it can have none
  (`_check_attribution`). Promises are frozen (`_check_plan_unchanged`, `study.py:598`), deletion is refused
  (`fallback`, `study.py:1034-1041`). Result: three paid repair rounds, then `StageError`. The plan prompt itself
  offers "survey" and "reviews" (`prompts/plan_study.md:17,21`).
- (b) Conceptual by method or argument. `conceptual` is described as "a framework or a theoretical argument"
  (`study.py:88`) but is met only by a Definition, a Distinction, or a Hypothesis/Interpretation with status
  proposed or hypothesised (`study.py:540-543`). Probe: a paper with a proposed Method, a Contribution and an
  inferred Interpretation → `contract:PaperA.conceptual` unmet.
- Who feels it: literature reviews, position papers, method or resource papers.
- Fix: in `check_plan`, refuse `synthesis` for a paper without outgoing links; let a proposed Method or
  Contribution count for `conceptual`.

**G5 (P1, confirmed). The default run path is the one nobody tested, and the contract describes only that path.**
- `--question-first` is off by default (`generate.py:204,368`). The default path writes questions from ledger
  occurrences with `generate_questions.md`. That prompt tells Haiku to point at documents ("the earlier field
  survey", "the paper that proposes the scheme", line 45), which `questions_from_papers.md:47` now calls a fault.
- In the default path only **required** occurrences are judged (`annotations.py:415`, `self.judged`) and only
  verified occurrences may be question targets (`benchmark.py:52`, `question_problems`). So Limitations, Methods,
  Assumptions and most Interpretations can never be asked about.
- `CONTRACT.md` section 6 (lines 296-328) documents the default path. The path that produced every kept
  question is cited in code as "CONTRACT 6b" (`benchmark.py:417`, `generate.py:277`), which does not exist.
- Fix: make question-first the default, delete or archive the ledger-question path, write section 6b.

**G6 (P1, confirmed). The question and gold stack was tuned on one fixture, and the fixture's words are now in the prompts and in a regex.**
- Trace: `curate.py:23-29` replaced paper ids by "the reference taxonomy", "the taxonomy paper", "the comparison
  study", "the case study paper". The regex `VAGUE_REFERENT` (`benchmark.py:97-100`) lists exactly
  `reference|case|comparison|taxonomy` among its modifiers.
- `prompts/questions_from_papers.md:47` names "the taxonomy paper", "a proposed taxonomy", "the taxonomy in X",
  "a comparison of ...". `prompts/gold_from_passages.md:35-36` names "an annotation study", "the rule",
  "a proposed taxonomy". These are development-example terms from information retrieval, against
  `CONTRACT.md:30`.
- The banned words "typically", "usually", "the usual scheme", "the existing rules"
  (`questions_from_papers.md:37`) match three v2 candidates on the fixture (Q08 "existing category schemes",
  Q14 "usually", Q23 "typically"; `curated_fixture_b/questions_practice_v2/private/candidates.json`).
- Probe of the regex: flags "the study of argument structure", "the analysis of stylometric features",
  "this approach", "the work function"; misses "the replication study", "the annotation study", "the legal
  study". A flagged question must be rewritten, and a rewrite that still matches is rejected
  (`benchmark.py:569-571`).
- Who feels it: any topic where "the study of X" or "the analysis of X" is normal wording; and every new topic,
  because the regex does not know its document nicknames.
- Fix: drop the modifier list (keep only determiner + head noun followed by a verb, or leave the judgement to
  `question_review`); replace the taxonomy phrases by examples from an unrelated field.

### P2

**G7 (P2, confirmed). Four promise kinds act as four paper archetypes, written in five places.**
`PROMISES` (`study.py:83-90`), `contract` (`study.py:530-552`), `generate_knowledge.md:38-41`,
`repair_study.md:59`, `add_promises.md:18`. No kind for a method, system, resource, formal or position paper.
`add_promises.md:18` maps "annotates" to `measured`, which then demands a design with measurements and an
established Result; a qualitative coding study has neither. The mapping mirrors pilot B's PaperB.
Fix: keep the kinds, but define each once in Python and inject it; add "builds" (a method or resource).

**G8 (P2, confirmed by probe). The measurement shape cannot carry a replication's key number, and numbers Haiku writes into statements bypass code.**
- One cell = subject × measure × context × condition → one value. No sample size, spread, interval or test.
- Differences exist only against a baseline row inside the same design (`compute_derived`, `study.py:330-341`).
  Probe: original 0.71 in PaperA, re-implementation 0.64 in PaperB → no derived value; declaring the original as
  baseline gives the blocking issue `derived:X2`; the replication table shows one row.
- "0.07 below the original" written by Haiku in a statement is accepted in prose, because `_allowed` takes every
  number found in any study text (`papers.py:185-191`). That number is not computed by code (repo rule,
  `AGENTS.md`, "Answer keys").
- `_fmt` prints every number with three decimals (`papers.py:33-34`), so a count of 120 becomes "120.000".
- Fix: let a design name a reference measurement of a cited paper; derive cross-paper differences in Python.

**G9 (P2, confirmed). Papers come out almost free of numbers and of references.**
- Five of the six pilot papers contain no quantity at all, only years and section numbers; the annotation study
  (3,795 words) contains exactly four values and no number of queries or annotators
  (`pilot_b_taxonomy/private/stages/papers.json`). The baseline papers have "640 participants", "48 readers".
- Cause: `write_paper.md:20` and `papers.py:266-271` allow only study numbers, and `generate_knowledge.md` never
  asks for sample or corpus sizes.
- References hold only papers of the collection: 0, 1 or 2 entries ("No earlier papers are cited in this
  work."). No authors exist; citations must use the full title (`papers.py:276-280`).
- Who feels it: every field; worst for empirical ideas (authorship verification, replication).
- Fix: ask the knowledge step for design facts (sizes, groups) as items; they then become allowed numbers.

**G10 (P2, confirmed). With default options every citation is accurate, so citation questions have one answer.**
`generate_knowledge.md:51`: all AttributedClaims are `accurate` unless OPTIONS ask. All 12 runs used
`"options": {}`. Fixture run4: 3 of 3 citation_fidelity verdicts are `supported`
(`curated_fixture_b/run4/private/gold.json`). No Python check tests that an option was honoured. The earlier
audit found "always exactly one overstated"; the fix moved it to "always zero".
Fix: let the plan decide a number (0–2) and check it in `validate_study`; run one practice with an option.

**G11 (P2, confirmed, n = 2). The plan prompt's own example shows up in both plans, and its two illustrations have the shape of the two development ideas.**
`plan_study.md:19` gives the role example "proposes the first taxonomy" (also `CONTRACT.md:66`). Pilot B PaperA:
"proposes the first taxonomy of ambiguous search intents". Pilot A PaperA (a why-question about dense retrieval):
"proposes the taxonomy of localized relevance types" (`pilot_a_legal/private/stages/plan.json`). Illustration 1
(`:41`) is experiment → follow-up experiment; illustration 2 (`:42`) is category scheme → annotation study that
applies it, which is pilot B. Other leaked examples: `review_study.md:31` "accuracy of two encoders" (retrieval),
`repair_study.md:59` "design implications" and `:61` "the reference taxonomy instead of the PaperA taxonomy"
(both pilot B).
Fix: remove "taxonomy" from the role example; add a third illustration of another shape (replication or critique).

**G12 (P2, confirmed by probe). A citation check added at 18:49 treats four-digit quantities as future years.**
`papers.check_citations` (`papers.py:210-233`, rule (c) at 229-232) fails a paper for any year-like token above
the paper's year and at most 2035. Probe, paper year 2021: "a random sample of 2030 documents", "the corpus
consists of 2024 essays", "rules that take effect in 2025" all fail. It also fails a paper that mentions a
same-year paper it does not cite. It is a blocking paper check in both pipelines and has had no practice run.
Fix: check only years printed next to a collection title.

**G13 (P2, confirmed). The design only works when all papers fit in one prompt.**
Question, gold and blind calls embed the whole corpus (`benchmark.py:159,459,586`, `validation.py:97`).
`--papers` is a setting (`generate.py:364`), but `PUBLIC_IDS` and `benchmark.py:572` assume `Paper[A-Z]`, and the
thesis target is about 20 papers. This is a structural limit, not a scientific one.

**G14 (P2, confirmed). The latest released kgbench questions carry one template and leak findings.**
`curated_fixture_b/run4/public/questions.json`: 6 of 20 contain "a proposed taxonomy of ambiguous search
intents" (the stand-in the current prompt forbids); 12 of 20 are two-part questions; Q07, Q14, Q15 and Q19 state
the rule or finding the answer should supply. Only 1 of 20 is confirmed to need two papers
(`run4/private/gold.json`, `cross_paper.needed_to_answer`). The newer prompts improved the v3 practice
candidates, but 4 of 23 were dropped and none was validated end to end.

**G15 (P2, confirmed in pilot A r3). A free-text role becomes a blocking requirement that asks for a verdict.**
`requirements` adds `PaperX.contribution` from role and contribution text (`study.py:560-571`); the reviewer may
report it as `contribution_absent` (blocking, never removable). Pilot A r3: "no verdict is reached",
"localization is not isolated as the cause" (`study_repair/v0.json`). An honest inconclusive paper can therefore
block the study, although `CONTRACT.md:21-24` says no causal explanation is required.
Fix: tell the reviewer that open, inconclusive or refuted outcomes deliver a "tests whether" role.

### P3

- **G16.** One link per paper pair (`study.py:236-237`): a paper cannot both replicate and dispute another
  (probe). Cited paper must be earlier in the list; no mutual citation. Ten link kinds, closed list.
- **G17.** Status is asked for non-claims: pilots give Motivation `open` or `inferred`, Assumption `inferred`,
  AttributedClaim `established`; the prompt's own illustration gives an attribution `inferred`
  (`generate_knowledge.md:69`).
- **G18.** Tests cover two shapes only (compost experiment, seed-dispersal taxonomy:
  `tests/kgbench/bench_fixtures.py`) plus recordings of pilots A and B. No replication, survey or confound case.
- **G19.** Constants set by hand, none tested on a second example: 4–20 propositions (`study.py:97`), 1200 words
  in code against 1500 in the prompt (`papers.py:14`, `write_paper.md:23`), integers up to 20 free
  (`papers.py:196`), `JACCARD_MAX`, `LEAK_TRIGRAMS`, `QUESTION_LEAK_TRIGRAMS`, the two effort settings
  justified by one fixture measurement (`benchmark.py:20-26,606,628`). Both plans date the papers 2027–2029,
  after today.
- **G20.** `write_paper.md:18` wants every statement once "in words close to the statement"; with full-title
  citations this gives every paper the same texture.

## 4. Structural invariants versus scientific restrictions

| Rule | Where | Class | Comment |
|---|---|---|---|
| Unique ids, public/private split, evidence spans and hashes | `annotations.py`, `validation.py` | invariant | keep |
| Cited paper is written and checked before the citing paper | `study.py:230`, `annotations.annotate` | invariant | needed so attributions are judged against final text |
| Every link carries one or more AttributedClaims | `study.py:498-503` | invariant (benchmark design) | gives citation questions their ground |
| Numbers in prose must come from the study | `papers.py:266-271` | invariant, too narrow | see G8, G9 |
| Papers connected, exactly N papers | `study.py:180,241` | invariant | fine |
| Four promise kinds and their witnesses by type | `study.py:530-552` | **restriction** | G4, G7 |
| One value per subject × measure × context × condition | `CONTRACT.md` section 2 | **restriction** | G8 |
| References only inside the collection, no authors | `papers.py:276-280`, `write_paper.md:21` | **restriction** | G9 |
| All citations accurate by default | `generate_knowledge.md:51` | **restriction** (default) | G10 |
| Role text judged as a deliverable | `study.py:560-571` | **restriction** | G15 |
| Whole corpus in one prompt | `benchmark.py`, `validation.py` | structural limit | G13 |
| One link per pair, 4–20 propositions, year rule | `study.py:97,236`, `papers.py:229` | **restriction** (small) | G12, G16, G19 |

## 5. Three ideas the pilots do not cover

Checked with hand-made plans and studies against the Python validators (confirmed), plus prompt reading (suspected).

| Idea | Fits the schema? | What bends or breaks | Unknown until run |
|---|---|---|---|
| **Replication study** | Mostly. Link kind `replicates`, relation `failsToReplicate`, same-year papers and `measured` + `synthesis` all pass | The key difference to the original is not computed by code (G8). No interval or sample size, so "fails to replicate" rests on two point values. Cannot both replicate and dispute (G16) | Whether repair can add measurements at all (pilot A could not, G1) |
| **Conceptual argument-mining paper** | Yes for definitions and distinctions; a three-paper all-conceptual study passes `validate_study`. Words like "proposition" and "claim" are no longer banned | A survey as first paper is a dead end (G4a). A framework stated as Method or argued as an inference does not count (G4b). "The study of …", "the analysis of …" are flagged in questions (G6) | The ledger: conceptual prose is where it failed (G2) |
| **Authorship-verification confound analysis** | Yes: verifier × corpus × condition → score; rival explanations as Hypotheses with `competesWith` | No correlation, regression or significance; corpus and sample sizes absent unless Haiku volunteers them (G9). Same shape as pilot A, which produced 0 measurements | Everything after the study stage |

## 6. Did recent fixes add new hardcoding?

| Fix (time) | New hardcoding | Finding |
|---|---|---|
| Promises and contract (14:15) | Four archetypes; "annotates → measured"; witnesses by proposition type | G4, G7 |
| Leak rule in study repair (18:11) | Pilot B wording in `repair_study.md:59,61` | G11 |
| `contribution_absent` example (15:31) | "accuracy of two encoders" in `review_study.md:31` | G11 |
| Source-referent filter (16:44–18:31) | Fixture nicknames in the `VAGUE_REFERENT` word list | G6 |
| Question prompt v5–v10 (16:23–18:22) | Taxonomy phrases; a word blacklist taken from three fixture candidates | G6 |
| Public leak check (17:23) | Generic `P\d{3}`, `E\d{3}`, `K\d{2}`, `Paper[A-Z]` | G3 |
| Citation timeline check (18:49) | Year regex with the bound 2035 | G12 |
| Effort settings (benchmark.py:24-25) | Chosen from one fixture measurement | G19 |

## 7. Checked and found sound

- No topic word of either development idea in Python; entity and design kinds are free text; designs,
  measurements, hypotheses and limitations are optional; values may be text; `refuted` and `inconclusive` exist.
- The earlier mandatory "two competing hypotheses + blocking limitation" template is gone from code and prompts.
- Paper and question id filters are built from the study's real ids (the word ban on "proposition" is gone).
- Options reach the plan, knowledge, writer, repair and question prompts (not yet exercised, G10).
- Illustrations in most prompts come from unrelated fields and are marked as illustrations.
- Categories are private and are a menu; `select` only spreads over the categories that exist.

## 8. Suggested order

1. Get one full run of A and one of B to finish with the current code (G1), with `--question-first`.
2. Practice run of the ledger on the fixture with the current policy prompts (G2).
3. Fix the three deterministic dead ends: ids (G3), unsatisfiable promises (G4), default path (G5).
4. Remove fixture words from the prompts and the regex (G6, G11); then one practice run on a **third** idea
   (a replication study is the cheapest: it reuses the measured shape and tests G8).
5. Only then tune thresholds and question wording again.
