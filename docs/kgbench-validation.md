# kgbench gold: corpus-wide validation (Dec 2026)

Principle: **generate locally, validate globally, search globally, score globally.** The problem this answers is
described in [open-problem-gold-scope.md](open-problem-gold-scope.md).

## Why local generation is kept

Each group of 3 papers and its questions and gold are still written by `paperfactory.kgbench` from that group alone.
Local generation keeps the gold traceable to a small, known set of papers and keeps the AND/OR evidence structure
the generator checks. The cost is that the gold assumes a closed world of 3 papers, while the systems search all 30.
The steps below close that gap without changing a question's wording and without telling a system which group a
question came from. There are no paper titles, ids or group names in questions, and no retrieval limited to a group.

## Pipeline

| Step | What | Code | Model |
|---|---|---|---|
| 1 Candidates | BM25 over all 846 paragraphs: a blind search (question only), a gold-aware search (question plus gold points), top 10 each, pooled and deduplicated. The systems' own citations were pooled too, the same way for every system, but sets resting on them alone were dropped (see below). | `experiments/kgbench-eval/candidates.py` | none |
| 2 Blind reading | Haiku sees the question and the blind and system-cited passages, never the gold, and says what the question asks and which readings it allows. | `validate.py` | claude-haiku-5-5 |
| 3 Compare | Haiku sees the gold, the step-2 reading and the new passages; it labels each passage (other_scope, supports_point, other_reading, ...) and makes one decision: KEEP, EXTEND_EVIDENCE, REVISE_GOLD, AMBIGUOUS, UNRESOLVED or EXCLUDE_FROM_PRIMARY. | `validate.py` | claude-haiku-5-5 |
| 4 Code checks | ids, labels, decision consistency; every quote must be an exact, unique part of its passage and is turned into paper offsets by code. A failed check gets one repair call, then UNRESOLVED. | `validate.py` | none |
| 5 Set check | A separate Haiku call sees one proposed evidence set (question, point, quotes with paper titles) and says full / partial / no; only "full" sets go on. | `validate.py` | claude-haiku-5-5 |
| 6 Proposals | Full sets become `add_evidence_set` fixes with status proposed; flagged questions go to a review sheet. Dry run on the real corpus. | `proposals.py` | none |
| 7 Hand audit | The author reads every proposed set and every flagged question; spans are widened to whole sentences or table rows with their header. | `audit_apply.py`, `review_fixes.py` | none |
| 8 Overlay | Accepted decisions go into `runs/kgbench/validation/gold_fixes.json`; gold.json is never changed. | scorer `kgbench.apply_fixes` | none |

## How cross-group evidence is represented

An added evidence set is one more OR alternative for a point; inside a set every span is needed (AND). A set may mix
new spans from any group with existing gold spans. New spans get ids `<fix id>:<n>` and are checked against the
paper text at load time. The scorer has no group filter: a cited passage from any group counts when it covers a
gold span. In this corpus no cross-group set passed: the hand check of all 133 cross-group search hits found none
that answers its question, and the validator proposed none.

## How ambiguity is handled

Questions are never reworded (rewording would mean rerunning every system). A question that fits two studies with
materially different answers is listed under `primary_exclusions` with a reason. The scorer then reports two
summaries: `summary` over all questions and `summary_primary` without the excluded ones. Both are reported.

## Fix file (overlay) operations

| op | Effect | Safety check |
|---|---|---|
| `set_field` | replace one gold field (verdict, reference_answer, min_papers, papers_options) | field must hold `old` |
| `add_evidence_set` | append one evidence set to a point (`target` = point id or `QL<n>`) | quotes match the paper at the offsets |
| `add_point` | append a point to required_propositions, essential_qualifications or optional_context | text present, id unused, evidence valid |
| `edit_point` | change a point's wording and/or evidence sets | `old` must match the current gold |
| `primary_exclusions` | leave a question out of the main summary | reason required, question must exist |

Only `accepted` fixes apply. The file records the gold.json hash of every group and refuses changed gold. Every
score report records the fix file's sha256 and the applied fix ids.

## What validation does and does not guarantee

It guarantees that every added span exists verbatim in its paper at the recorded offsets, that every decision was
read by the author, and that the original gold stays recoverable (old values are kept in each fix, earlier fix files
are kept as `gold_fixes.v1.json` ... `v3.json`). It does not guarantee complete evidence: the candidate pool is
fixed-size (top 10 per search) and missed real gold evidence for 81 of 181 questions, so more valid evidence may
exist. A quote that matches the paper proves the text exists, not that it supports the point. The Haiku validator may
share blind spots with the Haiku generator. Excluding ambiguous questions may make the main score easier; the
exclusions and their reasons are listed and the all-question score is always reported. The 181 questions were
already used for development, so this is not a held-out result.

## Revalidating after new papers are added

```bash
# 1 candidates over the new corpus (free); 2-5 validation (Haiku, about $0.006 per question)
services/thesis-scorer/.venv/bin/python experiments/kgbench-eval/candidates.py runs/kgbench runs/kgbench/validation/candidates_vN/all.json \
    --systems <answer dirs of every system>
.venv/bin/python experiments/kgbench-eval/validate.py runs/kgbench/validation/candidates_vN/all.json runs/kgbench/validation/validation_vN
.venv/bin/python experiments/kgbench-eval/proposals.py runs/kgbench/validation/validation_vN runs/kgbench/validation/validation_vN/proposals
# 6 hand audit of proposals.review.md and every proposed set, then accept into gold_fixes.json
# 7 rescore both systems on the GPU node (srun --jobid=<gpu job> --overlap --cpu-bind=none --mem=0 ...)
runs/kgbench/eval/score_gold_current.sh
```

`validate.py` refuses candidates made for another corpus version (corpus sha256). A changed gold.json makes the fix
file refuse to load. A new collection with no base hash loads, and fixes aimed at it are refused until the file is
updated. Incremental revalidation does not make the annotation exhaustive.

## Pilot and full validation report (validation v1, 10-11 Dec 2026)

| Item | Pilot (30 questions) | All 181 |
|---|---|---|
| Model decisions | 23 extend, 5 keep, 1 ambiguous, 1 revise | 126 extend, 27 keep, 23 revise, 3 ambiguous, 2 unresolved |
| Evidence sets passing the set check | 25 | 154 |
| ... after dropping system-cited-only (13) and redundant (28) | | 113 |
| ... after hand audit (7 rejected), accepted | | 106, plus 1 Table 2 set (R027) |
| Cross-group evidence additions | 0 | 0 |
| Questions revised (author decision) | | 10 (26 fixes) |
| Questions excluded from the main score | | 3 (H01_Q03, H05_Q04, H08_Q07: ambiguous) |
| Kept despite a flag | | H01_Q13 (validator failure), H06_Q16 (no real contradiction), H06_Q22, H05_Q08 |
| Scorer defects found | the group filter dropped cross-group citations (fixed before validation) | |
| Model cost | | $1.11, 736 Haiku calls incl. pilot iterations |

The pilot cases first reported as possible gold errors were checked against the records. Three answers cited papers
from other groups (H02_Q01, H03_Q01, H04_Q01): the validator labelled those passages other_scope, and the hand check
agreed, so the original gold was valid and the cross-group citations were not evidence for it. The answer that chose
a different study inside its group (H01_Q03) was a genuine ambiguity: the question names no study, and the original
study and its replication give different numbers. It is excluded from the main score. Genuine ambiguity was rare (3 of
181), so the optional schema for alternative interpretations was not needed. Annotation incompleteness was common
but mostly harmless: added evidence sets changed complete-evidence counts by 1 or 2 questions per system.

Source errors found: H06 PaperB credits the 1.5-1.7 lag ratio to Table 3, but the ratio comes from Table 2; R027 adds
Table 2 as evidence. H05 PaperC describes the 2018 audit's coding as single-pass, against its primary source; that
passage is not used as evidence.

Score effect, same answers and judge (`runs/kgbench/eval/full_global_gold/SUMMARY.md`): every gold version moved all
systems the same way, and the order of the systems never changed.
