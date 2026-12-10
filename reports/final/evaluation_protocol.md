# Evaluation protocol: generalization and baseline (recorded before any held-out run)

Status: written 2026-12-09, before any held-out run. Edits after the first held-out run must be appended
as dated amendments, never silent changes. Model: `claude-haiku-5-5` only for generation and pipeline
checks. The blinded rubric review (section 4) uses a stronger reviewer ("Fable-level") and is the one
declared exception; it never feeds back into generation.

## 1. Frozen held-out ideas (verbatim)

1. Authorship verification: whether methods rely on genuine stylistic characteristics or topic-specific vocabulary.
2. Human relevance assessment: why assessors disagree when interpreting ambiguous information needs and how alternative annotation guidelines influence their reasoning.
3. Argument mining: how competing definitions of argumentative support affect interpretation and classification of persuasive texts.
4. Scientific reproducibility: why two implementations of the same published method produce different conclusions despite following its reported procedure.
5. Temporal information needs: how changing information needs affect relevance assessment and interpretation of search results over time.

Development pilots (not held-out, already used): legal retrieval, search-intent taxonomy.

## 2. Run order, budget, and tuning rule

Order (by methodological contrast, so that early runs test the widest different behaviour):

1. Idea 4, reproducibility: empirical / replication. Needs implementations, runs, numbers that differ; tests
   quantitative claims and contradictory results across papers.
2. Idea 3, argument mining: conceptual / annotation. Little or no measurement; tests that qualitative
   knowledge is first class (CONTRACT: no mandatory numbers or experiments).
3. Idea 1, authorship verification: experimental with confound analysis. Controlled comparison, a
   confound that must be argued, mixed evidence.
4. Idea 2, human relevance assessment: annotation / disagreement study. Close to the dev pilot
   "search-intent taxonomy" and to idea 5, so lower contrast.
5. Idea 5, temporal information needs: longitudinal / interpretive. Overlaps ideas 2 and 3 in relevance
   judgement, so it runs last.

Reasoning: ideas 4, 3, 1 are the three most different research shapes (replication, conceptual, controlled
experiment). If the budget stops after three, the result already spans the shapes. Ideas 2 and 5 are
closer to each other and to a dev pilot, so they add the least new information per run.

Budget rule. Run ideas in this order until the budget is spent. Report the actual subset run and why the
rest were not run. A failed run (pipeline error, too few questions, paper rejected) is reported with its
failure stage and cost; it is never dropped, replaced or re-run silently. One re-run with an unchanged
pipeline is allowed only for an infrastructure fault (timeout, rate limit) and is reported as such.

No-tuning rule. No prompt, validator or config is tuned on these ideas before their results are measured and
recorded. If a held-out idea is used to find and fix a pipeline defect, that idea becomes a development
example (listed as such in the report), and a fresh held-out idea from the reserve below replaces it. The
replacement is frozen before it is run. Scores of a promoted idea are reported separately as development.

Reserve ideas (not overlapping the five above or the two pilots; none seen by the pipeline):
- R1 (IR): Query performance prediction: why predictors that work on one test collection fail on another with the same retrieval model.
- R2 (NLP): Benchmark contamination: how overlap between pretraining data and evaluation sets inflates reported progress and how detection methods disagree.
- R3 (scientometrics): Citation context analysis: how the same cited work is described differently across citing papers and what this says about citation function.

If a reserve idea is also consumed, the next is drawn by the same rule and frozen first.

## 3. Per-collection assessment

Each collection gets one record with these fields. Mark each as deterministic (D), LLM-assessed (L) or
human-reviewed (H).

| Field | How assessed |
|---|---|
| methodology (what kinds of study the papers use) | L, H spot check |
| contribution types (promise kinds per paper) | D from the study file |
| paper relationships (link kinds, connectivity) | D |
| knowledge diversity (distinct commitments, entities, kinds) | D counts, L judgement |
| naturalness (reads like a real paper of this field) | L rubric, H |
| coherence (consistent within and across papers) | D contradiction checks, L |
| question types (category counts) | D |
| answer complexity (propositions and evidence sets per question, papers per answer) | D |
| evidence distribution (spread over papers, sections, categories) | D |
| success or failure (per stage, with reason) | D |
| repairs (number, kind, rounds, removals) | D |
| cost (new and replayed tokens, calls, wall time) | D |

Terminology substitution vs real adaptation check. For every held-out collection, a reviewer (blinded
rubric reviewer plus the author) decides whether the papers are really adapted to the new field or are a
dev-pilot collection with nouns swapped. Evidence examined: (a) are the methods, measures and
failure modes native to the field (for example annotator agreement for idea 2, confound controls for idea 1);
(b) do the questions need field reasoning, or would they survive replacing field words with the pilot's words;
(c) a deterministic overlap measure: share of structural skeletons (paper roles, link kinds, question
templates) identical to the dev-pilot collections. Verdicts: adapted / partly / substitution, each with a
cited example. A substitution verdict is reported as a failure of generalization.

## 4. Baseline comparison

Baseline: a simple one-shot or few-step Haiku generator without the knowledge-guided pipeline (no study
file, no ledger, no checks), given the same idea.

Matched between pipeline and baseline: the five ideas; the same Haiku model and effort settings; paper
count; target paper length; question count requested; the downstream procedure (the same question
validation, blind answering and selection code); the same evidence representation (the baseline's papers
are split into the same passage/sentence ids so evidence can be compared). Differences are only the
generation method.

Blinding. Outputs are exported as papers + questions + gold only, with pipeline metadata stripped (no
study, ledger, repair logs, stage names, ids or file layout that reveal origin) and arm labels shuffled.
A Fable-level reviewer scores each collection with the rubric below. Reviewer sees nothing about cost.

### Rubric (1-5 each; half points not allowed)

A. Paper quality (per collection)
- A1 Scientific coherence: 1 = papers contradict themselves or each other; 3 = minor inconsistencies; 5 = fully consistent, claims follow from stated methods.
- A2 Naturalness: 1 = obviously template text; 3 = readable but generic; 5 = could pass as a real paper of the field.
- A3 Relatedness: 1 = unrelated papers; 3 = shared topic only; 5 = papers build on, test or conflict with each other in specific, checkable ways.
- A4 Methodological fit: 1 = method does not fit the idea (for example fake experiments for a conceptual idea); 3 = fits partly; 5 = each paper's method fits the idea and the field.
- A5 Knowledge diversity: 1 = same point repeated; 3 = several distinct points; 5 = many distinct findings, definitions, limitations.

B. Benchmark quality (per question set)
- B1 Answerability: 1 = most questions not answerable from the papers; 3 = about half; 5 = all answerable, answer traceable.
- B2 Gold correctness: 1 = gold often wrong; 3 = sometimes imprecise; 5 = correct and complete on a spot check of every question.
- B3 Evidence quality: 1 = evidence missing or irrelevant; 3 = relevant but incomplete; 5 = complete, minimal evidence sets.
- B4 Question variety: 1 = one type; 3 = two or three types; 5 = broad range of types and difficulty.
- B5 Multi-paper need: 1 = all single-passage lookups; 3 = some need two papers; 5 = most need combining papers or reasoning.
- B6 Non-guessability: 1 = answerable without the papers; 3 = some are; 5 = none are.

C. Engineering (reported, not rubric-scored by the reviewer unless noted)
- C1 Cost per released question (D). C2 Wall time (D). C3 Yield: retained questions / requested (D). C4 Failure rate and repair count (D). C5 Reproducibility: same inputs and cache give same output (D; scored 1 = not reproducible, 5 = byte-identical).

Property sources:
- Deterministic: counts, ids, evidence consistency, cost, yield, repairs, overlap measures, C1-C5.
- LLM-assessed (Haiku pipeline checks and the blinded reviewer): A1-A5, B1, B3-B6 judgement.
- Human-reviewed (author, spot check of every kept question for 3 collections at least): B2, and the
  terminology check in section 3. Where a human and the reviewer disagree, report both.

Reporting. Descriptive only: per-idea tables and the raw rubric scores of both arms, with reviewer
justifications quoted. No significance tests and no claims of statistical superiority (n is at most 5
ideas). Unfavourable results (baseline better on any item, pipeline cost or yield worse) are reported in
the same table, not moved to an appendix. Agreement between Haiku and the reviewer is correlated
evidence, not proof of validity.

## 5. Minimum usable question threshold

Proposal: a collection of 3 papers is usable for benchmark use if at least 12 questions are retained after
validation; target about 20.

Justification: with 12 questions spread over at most 9 categories and a cap on plain factual lookups
(20 percent), each category has about one to three questions, enough to show variety but not to
compare systems per category. Below 12, one question is over 8 percent of the set and the question mix
is mostly decided by chance. About 20 gives a usable mix (at most 4 factual, the rest reasoning) and
keeps validation cost bounded.

This threshold is not sufficient for success alone. A collection counts as successful only if it also
passes the paper checks (no unresolved integrity problems), the terminology check (not substitution),
and the human spot check of gold. Reaching the threshold with low-quality questions is reported as a
failure. A collection below the threshold is reported as under-yield, with the stage that removed the
questions.

## Amendment 1 (2026-12-09, before any held-out run)

Section 1 is replaced by ten user inputs written in varied styles and lengths (questions, problems,
hypotheses, objectives, informal interests), so the test uses natural user wording, not ten uniform
instructions. Inputs H03 and H08 use the short versions. The list is frozen verbatim in
`heldout_ideas_v2.jsonl`, sha256 `701e958ed02247e6a051add3671595576ecef018aabe9a3b1262eaebaa4967ff`
(`heldout_ideas_v2.sha256`). H02, H03, H04, H05 and H06 cover the five topics of the old section 1, reworded.
Known limit: topic and wording vary together, so the result shows robustness across inputs but cannot
isolate the effect of wording or length. H07 and H10 are close to this thesis's own area and are reported
with that caveat.

Run order (widest contrast first): H05 reproducibility, H04 argument quality, H03 authorship, H09 web
indexing ethics, H01 late interaction, H06 Wikipedia over time, H08 creative search, H02 assessor
disagreement, H07 knowledge-graph exploration, H10 citation-grounded answers. Budget, no-tuning and failure
rules of section 2 apply unchanged: the generator, prompts and validators are not edited during these runs;
the question step runs as is (categories are a menu, not a quota).
