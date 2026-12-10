# Printed case study H05

A black-and-white A4 print-out that follows one example from start to end: one research idea, the three made-up
papers the generator wrote from it, four of its questions, the answers of system N and of PaperQA2, and the scores.
No mark, figure or table needs colour. Everything in it is synthetic (claude-haiku-5-5).

## Rebuild (one command, from the repository root)

    uv run --no-project --with reportlab --with pypdf --with pymupdf --with matplotlib \
        python experiments/case-study/src/build.py

It writes the PDFs to `out/` and prints the page counts and the checks. No model is called. Add `--png DIR` to
also render every page to a grey-scale PNG for checking the layout by eye (`--only 4,5` limits that to some parts).
matplotlib is needed only for its fonts (STIX General, DejaVu Sans); pymupdf only for `--png`.

## What is in `out/`

| File | Content |
|---|---|
| `case-study-H05.pdf` | all parts in reading order, pages numbered through |
| `0-cover-and-contents.pdf` | title, what this is, contents with page numbers |
| `1-architecture-data-generation.pdf` | Figure 1: `paperfactory.kgbench`, five stages, Haiku calls and code |
| `2-architecture-system-N.pdf` | Figure 2: `backend/evqa/research`, the agent loop of system N |
| `3-architecture-evaluation.pdf` | Figure 3: thesis-scorer "Simplified kgbench scoring", adapters, stages |
| `4-idea-and-three-papers.pdf` | the idea, a legend, the three papers word for word with marks, Table 4.1 |
| `5-four-questions.pdf` | Q06, Q01, Q05, Q21: key, both answers verbatim, scores by stage |
| `6-evaluation-report.pdf` | results for H05 and for all 181 questions, known limits |

## Sources (read only)

- `runs/kgbench/heldout_H05/`: `public/papers/*.md`, `public/questions.json`, `private/idea.json`, `study.json`
  (the plan), `ledger.json` (evidence with character offsets), `gold.json`, `manifest.json`.
- `runs/kgbench/heldout_eval/`: `full/N/answers`, `full/pqa/answers`, `full/scorer_in`, `full/scores`, `summary.md`.
- `runs/kgbench/heldout_summary.md`, `docs/prism-kgbench-problem.md` (the limits in Part 6).
- Figures 1 to 3 are drawn from the kgbench `README.md` and `CONTRACT.md`, the code of `backend/evqa/research`,
  and `services/thesis-scorer` (`README.md`, `kgbench.py`) with `runs/kgbench/heldout_eval/scripts/`.

`runs/` is git-ignored. If it is missing, the build cannot run; the PDFs in `out/` are the kept result.

## How the marks in Part 4 are placed (`src/data.py`, `src/annotate.py`)

- **Evidence spans (E..)**: start and end character from `ledger.json`. The build compares `text[start:end]` with
  the recorded quote for every span and reports any mismatch (currently 100 of 100 equal).
- **Measurements (V..)**: the table cell in the row of the subject and the column of the context, value equal
  (36 of 36 found).
- **Planned points (K..)**: the generator keeps no position for them. Code marks the one to three neighbouring
  sentences that hold the largest share of the planned statement's words (at least 60 %). This is the only
  rule of thumb; Table 4.1 in Part 4 lists the share for each of the 73 points.
- The build also checks that the printed words of each paper equal its source file, that every statement in the
  comment boxes of Part 5 still matches the records, and that the pooled row of `summary.md` can be recomputed
  from the per-question scores. A failed check is printed under "problems".

## Files in `src/`

| File | Does |
|---|---|
| `build.py` | builds all parts twice (page numbers run through), merges them, prints the checks |
| `data.py` | loads and verifies everything; locates planned points and measurements |
| `common.py` | fonts, page head and foot, tables and boxes for the text parts |
| `diagram.py` | `Sheet` class for the architecture figures (from `runs/case-study-old/src/diagram.py`) |
| `arch_generation.py`, `arch_system.py`, `arch_evaluation.py` | Figures 1 to 3 |
| `annotate.py` | Part 4: own line breaking with source offsets, marks, margin notes |
| `questions.py`, `report.py`, `cover.py` | Parts 5, 6 and 0 |

To print other questions in Part 5, change `PICKED` in `data.py` and add their one-line reasons and comment
texts in `questions.py` (`WHY`, `SEE`, and the matching checks in `guard()`).
