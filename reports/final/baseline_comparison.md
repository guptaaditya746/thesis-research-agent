# Baseline comparison

(The comparison itself is not written yet. Only the practice run below exists.)

## Baseline practice run (development idea, NOT part of the comparison)

Practice run of the paper-first baseline (`paperfactory.kgbench.baseline`) on a neutral development idea, to
exercise the pipeline before any held-out run. Idea: "How readers judge the credibility of anonymous online
reviews, and which textual cues they rely on." (not a held-out or reserve idea). Output:
`runs/kgbench/baseline_practice_001/`, log `runs/kgbench/baseline_practice_001.log`. Haiku only, no code or
prompt changes were needed.

**Status.** ok, no crash, no retries of the run. 474 s wall time. 116 calls (115 new, 1 replayed, 1 failed
attempt in `compare`, recovered). Total new cost reported 0.35 USD-equivalent (log `new_cost_usd`, summed).

**Papers** (3, synthetic, from a plan call then one call per paper):
| Paper | Title | Words |
|---|---|---|
| A (2019, experiment) | Which Textual Cues Make an Anonymous Review Look Credible? | 2552 |
| B (2021, think-aloud) | How Readers Explain Their Trust in Anonymous Reviews | 3046 |
| C (2024, conceptual) | Credibility Without Identity: Reconsidering Cue-Based Accounts of Review Trust | 3010 |

**Questions.** 29 candidates generated, 25 kept, 0 rejected, 4 in the review queue (Q06 blind answer
contradicts gold; Q08, Q10, Q14 gold not supported by the cited text). Final public set = 20 (the requested
number). By category kept: explanation 4, methodology 3, factual 3, contradiction_uncertainty 3,
citation_fidelity 3, conceptual 2, synthesis 1, scope_limitations 1. Papers per answer: 10 questions need 1
paper, 8 need 2, 2 need 3. Flags on kept questions: gold_repaired 11, blind_partial_coverage 14,
qualifications_incomplete 9, blind_incomplete 3, cross_paper_inconclusive 3.

**Calls and new tokens per stage** (new in / new out incl. thinking where reported as out; calls):
| Stage | Calls | New in | New out | Thinking |
|---|---|---|---|---|
| plan | 1 | 4.6k | 1.1k | 0.5k |
| papers | 3 | 17.1k | 18.4k | 2.3k |
| questions | 1 | 23.1k | 10.6k | 8.1k |
| gold | 6 | 154.6k | 159.5k | 135.0k |
| closed_book | 6 | 27.0k | 4.5k | 0.1k |
| blind | 14 | 205.7k | 20.1k | 5.8k |
| compare | 47 | 253.6k | 32.7k | 23.9k |
| judge | 23 | 223.3k | 47.7k | 42.9k |
| repair_gold | 15 | 123.7k | 20.0k | 8.2k |

Note: the validation stages (blind, compare, judge, repair, closed_book) use about 70 percent of the input
tokens. They come from the shared question and gold validation code, not from the baseline-specific stages.

**Example questions** (evidence quotes are verbatim from the ledger):
1. Q12 (explanation, 2 papers): "How does the verifiability of specific detail in a review affect its
   contribution to perceived credibility?" Gold: the experiment found specific language raised credibility most
   for concrete, checkable events; the think-aloud study found concrete event detail cited in 71% of credible
   judgments; the later conceptual paper explains this through authenticity inference. Evidence E036 (Paper A):
   "Specific language raised credibility ratings by a substantial margin, and the effect was largest for reviews
   that described concrete, checkable events." E022 (Paper B): "Concrete, checkable event detail was the cue
   most often cited for credible judgments (71% of them)..."
2. Q15 (contradiction_uncertainty, 1 paper): "What remains unresolved about whether the cues readers mention are
   the same cues that carry the most weight in credibility ratings?" Gold: unresolved; spelling is often named
   but weakly influential, length is influential but seldom named. Evidence E017 (Paper B): "Salience to readers
   and influence on ratings are different properties, and a credible account of review trust needs both." E093:
   "Some features, such as spelling, are salient but weakly influential in the controlled setting." E051:
   "Others, such as length, are influential but seldom named."
3. Q18 (explanation, Paper C): "How would a reader's prior expectation about a reviewer change how diagnostic a
   given textual cue is?" Gold: under the authenticity-inference framework a cue is read against the expected
   look of an authentic review. Evidence E100: "Where a reader expects authentic reviews to be detailed, the
   presence of detail confirms and its absence disconfirms." E101: "Where a reader expects a review to be
   extreme because the experience was extreme, extremity is less diagnostic of motive."
Also read: Q01 (methodology, gold 0.81-point specific-vs-vague difference, CI 0.63 to 0.99, with a one-restaurant
qualification) and Q06 (review queue).

**Description of the papers.** Each is a plausible, coherent paper with abstract, sections, tables and a short
reference list; prose is fluent and fairly uniform in tone. Cross-paper facts agree (640 participants; 48 readers,
1,412 cue mentions; spelling weak, length non-linear). B and C cite A (and C cites B) by title and year, and
the links are sensible (B explains cues readers cite, C disputes the salience account). Reference lists are
bare titles with years, no authors or venues.

**Problems found.**
1. Time order breaks: Paper A (2019) already discusses "a subsequent annotation study" and "a later conceptual
   analysis that disputes the explanatory claims made here" (abstract, section 1, section 5). A real 2019 paper
   cannot cite a 2021 and a 2024 paper. The plan's link structure leaked into the earliest paper. This is also
   a question-leak risk: Paper A alone answers some cross-paper questions.
2. No question is of type claim_verification in the kept set (Q06, the only one, is in the review queue), and the
   generator offered only one synthesis question; cross-paper questions are 10 of 20.
3. Gold repair rate is high (11 of 20 flagged gold_repaired) and 14 of 20 have blind_partial_coverage, so many
   golds ask for more than a blind reader finds in the papers.
4. Papers are short (about 2.5k to 3k words), and all three are about one restaurant review stimulus, so variety
   is low. Facts are shared across papers (same numbers repeated), which makes questions easy to satisfy from one
   source.
5. `knowledge counts` in the manifest show only 3 Contribution and 3 AttributedClaim propositions, 0 designs,
   0 measurements, as expected for a baseline with no study file.
6. One failed call in `compare` was retried successfully (infrastructure fault, not a code bug).

## Citation integrity fix and practice run baseline_practice_002 (9 Dec 2026)

**Problem.** `baseline_practice_001` is an invalid development artifact (marked by `runs/kgbench/baseline_practice_001/NOTE_INVALID.md`,
outputs unchanged): PaperA (2019) lists the 2021 and 2024 papers in References and discusses them in the text. The
plan check only compared list positions, and the written papers were never checked for later papers or for the
title/year of what they cite. The knowledge-guided pipeline had the same gap in the written text (its study checks
years in the plan only).

**Fix (both pipelines, same function).**
- `kgbench/papers.py` `check_citations(md, paper, collection, cited_titles)`: a paper may not name a collection paper with a later year (or the same year and not cited), may not give a collection paper a year other than its recorded year, and may not mention a later year. It is called from `papers.check_paper` (knowledge-guided writer, when a study is given) and from `baseline.check_paper` (baseline writer); a failure triggers the normal repair retry. It is also audit check 7, `citation_integrity` (`audit.py`), so any run can be re-checked after the fact.
- `baseline.check_plan`: years must not decrease and a paper may not cite a later-year paper.
- Prompts: `baseline_paper.md` rule 0 (cite only the CITED papers, all earlier; never mention later papers or years; exact title and year as given) and `baseline_plan.md` (same or earlier year only). Old versions in `prompts/v10/`.
- Tests (no model calls): `tests/kgbench/test_baseline.py` (shared check, baseline wiring, plan years, and the recorded practice_001 anachronism: PaperA flagged for both later papers), `test_audit.py::test_citation_integrity`.

**Practice run baseline_practice_002** (same idea as 001, budget 1.5M tokens).
- Status ok; 88 calls, all new, 0 replayed; 946,007 in + 299,737 out (1.246M, below the 1.5M budget; of the output 210,672 is thinking); cost $0.328; 594 s wall.
- The three papers were written in one call each (no repair retries), plan years 2019, 2021, 2025.
- 20 questions released (kept by category: methodology 5, conceptual 4, explanation 3, synthesis 2, citation_fidelity 2, others 1 each); 4 rejected, 4 in the review queue. Claim verification now has 1 kept question.
- Audit (`paperfactory.kgbench.audit`, report `reports/final/audit_baseline_practice_002.md`): PASS on all 7 checks including `citation_integrity` (no later paper, no later year, no wrong title/year).
- Practice runs are development only; the numbers above are not comparison results.
