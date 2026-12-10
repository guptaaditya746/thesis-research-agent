# Open problem: closed-world gold, open-world search

Written 10 Dec 2026 to ask for outside advice. Self-contained; no repository knowledge needed.

## Setting

- A master's thesis evaluates a question-answering agent over scientific papers. The agent must cite the exact
  passages behind its answer.
- The papers are synthetic. A generator takes one research idea and writes a **group of 3 related papers**
  (e.g. an original study, a replication, a related study). It then writes questions about that group, with gold:
  - a reference answer;
  - required propositions;
  - essential qualifications;
  - evidence spans as character offsets, as alternative sets (any one set suffices; every span in a set is needed).
- Gold is made per group. The generator sees only the 3 papers of its group.
- The test corpus is 10 groups = 30 papers, about 61k words, with 181 questions. All groups are in one field
  (information retrieval / evaluation research), so topics overlap between groups.
- The agent searches the **whole corpus** (all 30 papers). It does not know which group a question came from:
  realistic use means an unknown document collection.
- The scorer checks the answer against the gold propositions (an NLI model). It checks evidence coverage only
  against the question's own group; passages from other groups are dropped.

## The problem

The gold assumes a closed world (3 papers). The agent works in an open world (30 papers). Two failures follow:

1. **Ambiguity inside a group.** A question does not say which study it means. Example: "How were queries sampled
   in a comparison of scorers across topic-count subsets?" Both the original study (300 queries per subset) and
   its replication (200/150/100) fit. The gold expects the original. The agent answered from the replication and
   was scored as contradicting the gold.
2. **Relevant papers in other groups.** Another group may hold evidence that is relevant, similar, or
   conflicting. The gold does not list it. The scorer drops it. A correct answer that uses it may be penalised,
   and an answer that blends groups may slip through. In a 20-question pilot, 4 answers used papers from other
   groups and 1 picked a different study inside the group.

This gets worse with a planned set of "general" questions across all 30 papers, and with a larger corpus.

## Constraints

- Generation cost: one small, cheap model (Claude Haiku) writes papers and gold. A joint world of 50 papers is
  too expensive and too long for its context.
- Gold must stay traceable: every gold statement is tied to exact character spans, checked by code.
- The benchmark must stay fair to a baseline (PaperQA2) that also searches the whole corpus.
- We want the smallest change that makes the scores defensible in a thesis.

## Options we see (not yet chosen)

- **A. Scope the search** to the question's own group. Cheap and matches the gold, but drops the realistic
  unknown-collection setting.
- **B. Generate one big world** (e.g. 50 papers) and write questions over all of it. Correct, but expensive and
  over the model's context.
- **C. Self-anchoring questions.** Each question names a distinctive feature of its study (its data set, design or
  year) so that only one study fits. Cheap; removes failure 1. Failure 2 remains for questions that should span
  several papers.
- **D. Post-hoc cross-group gold check.** For each question, after generation, search the other groups with exact
  or lexical search for passages that would change the answer. Then add them as alternative evidence, rewrite the
  question to be unique, or drop it. Cost grows with the number of questions, not with the number of papers in a
  joint world.
- **E. Topic separation by design.** Choose ideas so that groups do not share key terms. This reduces overlap but
  makes the corpus less realistic.
- **F. Scope-aware scoring.** The answer must state which study it is about, and it is scored as correct for that
  stated scope.

## Question for advisers

What is the minimal, defensible way to make gold written per group valid when the agent searches the whole corpus?
Is a combination like C + D enough? Is there a standard practice for this (open-domain QA benchmarks built from
closed-context gold)?
