# Question and gold fixes (P1 findings), 9 Dec 2026

Code under `services/paper-factory/src/paperfactory/kgbench/` (kgbench/). Prompts versioned: old copies of
`questions_from_papers.md`, `gold_from_passages.md`, `judge_gold.md` are in `prompts/v11/`. Model: claude-haiku-5-5.
Tests: `uv run pytest src/paperfactory/tests/kgbench -q` = 285 passed; `uv run ruff check src/paperfactory/kgbench` clean.

## Changes

| finding | change |
|---|---|
| G6 | `benchmark.py:97-100`: modifier list cut to ordinals/relations (first, later, proposed, original, cited ...); taxonomy/case/comparison/reference/survey/trial removed, nothing added. `questions_from_papers.md` rules D and 3, `gold_from_passages.md` (referent_clear, no_leak, rewrite rule): fixture words replaced by a description of the fault and examples from other fields (sensor, calibration, trimming). |
| P1-1 | `gold_from_passages.md`: essential only if leaving it out makes the answer misleading or fails the question, with a per-caveat test; other caveats and other acceptable answers go to `optional_context` (no counts). `judge_gold.md` rule 3 follows the same test. No schema change. |
| P1-3 | Per the new instruction: closed-book coverage stays a diagnostic (`guessable` flag, not blocking). Leakage is blocked only by the existing `no_leak` review boolean and `question_leak` / `rewrite_leak`. No code change. |
| P1-2 | `validation.py:588-596`: when the single-paper check says one paper suffices, `min_papers` = 1 and `cross_paper.min_papers_from_evidence` keeps the old value; inconclusive stays recorded as `cross_paper.needed_to_answer: "inconclusive"` and the flag. The gold is copied, not changed in place. No question is forced or restricted. |
| P1-5 | `gold_from_passages.md`: verdict decided from the passages only; overstated -> `insufficient_support`, opposite -> `contradicted`; one illustration with an overstated citation. Nothing planted. |
| P1-9 | `validation.py:297` `BLOCKING_FLAGS = (qualifications_incomplete, answer_not_itemised)`; `validation.py:392` sends such a question to `needs_review` and the queue. Both mean the gold itself is faulty. Closed-book, blind-answer and paper-count flags stay diagnostics. |
| P1-8 | `gold_from_passages.md` evidence_sets: a sentence that needs its neighbours is listed with them (AND); a complete restatement elsewhere is another inner list (OR). Prompt only. |
| G3 | `validation.py:491-533`: `check_public` no longer uses `E\d{3}`, `P\d{3}`, `K\d{2}`; it checks the run's own ids (evidence ids, occurrence ids, paper labels from the gold and public file names) plus `PaperX:Pnn`, `PaperX`. `papers.py:169-173,266`: a study id that is also a word of the study's own text is not a leak. Tests: V1, P300, E171, K12 pass; a real E001, K03, PaperA fail. `study.py:95` (id scheme) not touched (owned by another agent). |
| G5 | `generate.py:~426-430`: question-first is the CLI default; `--ledger-questions` selects the old path (`generate_collection(question_first=False)` unchanged for callers). `CONTRACT.md:330` section 6b written. |
| E4 | `generate.py:63` `code_version()` -> manifest key `code_version` (git describe, commit, dirty flag, hash of kgbench `*.py`, prompts, ontology). Practice run: `8d5f11d-dirty`, source hash `141463d00cd2795b`, 33 files. |
| retained vs released | `generate.py:107-110` `_counts`: `questions_validated_kept` and `questions_retained_not_released` (ids kept but cut by the cap). `_write_outputs`, audit, study, baseline untouched. |

Tests added: `test_validation.py` (blocking flags, diagnostics do not block, min_papers recording), `test_gold_semantics.py` (G3 and the regex), `test_generate.py` (CLI default, code_version).

## Practice run v4 (new dir `runs/kgbench/curated_fixture_b/questions_practice_v4/`)

Same fixture papers, `--fixture input`, no reuse. v3 had no validation stage, so the v3 closed-book figure was measured now on the v3 gold with the same code (scratch script, 8 calls, 51k tokens, not counted below).

| number | v3 | v4 |
|---|---|---|
| candidates / gold written / dropped in gold | 23 / 19 / 4 | 27 / 20 / 7 |
| natural (first review, of answerable) | 19 of 19 | 20 of 20 |
| no_leak (first review) / rewritten | 16 of 19 / 6 | 14 of 20 / 7 |
| closed-book full coverage | 2 of 19 (11%) | 4 of 19 (21%) |
| essential qualifications per question | 1.21 (dist 0:1, 1:13, 2:5) | 1.05 (0:6, 1:7, 2:7) |
| optional-context items per question | 0.68 | 1.85 |
| required propositions per question | 2.0 | 2.15 |
| min_papers (gold) | 1:16, 2:3 | 1:17, 2:2, 3:1 |
| min_papers changed by the single-paper check | n/a | 0 |
| citation-fidelity verdicts | 3 supported, 0 negative | 2 supported, 0 negative |
| review queue | n/a (no validation) | 1 (Q15, gold_unsupported) |
| validated kept / rejected / needs_review | n/a | 18 / 8 / 1 |
| new tokens (in + out) | not recorded | 957,873 (682,295 in, 275,578 out) |
| replayed tokens | 0 | 0 (56 calls, all new) |

v4 manifest: status ok, integrity pass, retained-not-released `[]` (18 kept, cap 20).
v4 flags on kept questions: gold_repaired 6, blind_partial_coverage 5, guessable 4, blind_incomplete 2,
blind_quotes_not_found 2, synthesis_single_paper 2. No blocking flag fired.
v4 rejected: 7 no_valid_gold (5 rewrites still copied the answer, 1 rewrite stated the gold, 1 still referent-unclear) and 1 near_paraphrase.

## Reading the numbers

- Naturalness cannot discriminate: the gold call's own `natural` boolean is true for every question in both runs (it is a self-judgement of the same model). It is not evidence of improvement.
- Qualifications per question fell slightly (1.21 to 1.05), and 6 questions now have none; extra caveats moved to optional context (0.68 to 1.85). One run each, so this is a direction, not a measured effect.
- Closed-book coverage went up (11% to 21%), within noise for 19 questions; it is recorded, not used as a gate.
- No negative citation-fidelity case appeared in either run: the papers of this fixture describe their cited work fairly, which is what the instruction says to expect when nothing is planted.
- min_papers: most gold already used one paper; the single-paper check had nothing to change here. The new recording path is covered only by a unit test with a mock, not by this run.
- The qualification rule is untested on a second idea. No test run was done (prompts changed; this is the practice run only).
