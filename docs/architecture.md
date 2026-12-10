# Architecture

Two systems. The **Paper Factory** writes made-up papers whose true numbers are known. **EVQA** answers questions
over those papers and cites the exact characters behind each number. Printed one-page diagrams of both, traced
from this code: `docs/architecture-pdf/paper-factory-architecture.pdf`, `docs/architecture-pdf/evqa-architecture.pdf`
(source `runs/case-study-old/src/`).

## 1. Paper Factory (`services/paper-factory`)

**Main generator: `paperfactory.kgbench`** (knowledge-guided papers and benchmark). One idea becomes a small
collection of papers plus questions with semantic gold, in five stages:

```
1 compact world    Haiku writes propositions, designs, measurements, tables, links; one review, one repair
2 papers           Python builds briefs and renders tables (numbers from the world); Haiku writes the prose
3 integrity        one check per paper; material/minor severity; paragraph repair, then sentence-level correction
4 questions, gold  question-first from the finished papers; minimal, sufficient gold with AND/OR evidence sets
5 validation       batched blind answer, coverage, gold judge, closed book; export audit with 8 checks
public: papers + questions.json     private: study, ledger, gold, integrity, manifest
manifest status: ok / development_only / insufficient_questions / integrity_failed / failed
```

Output: `runs/kgbench/<run>/public/` (`papers/paper_a.md` ..., `questions.json`) is all an answering system may
see; `private/` holds `gold.json` (per question: `required_propositions`, `essential_qualifications`, each with
`evidence_sets`), `ledger.json` (every evidence quote with paper, `start`, `end`, `sha256`) and `manifest.json`.
Scoring: `thesis-scorer score-kgbench RUN ANSWERS_DIR` (one answer JSON per question; `services/thesis-scorer`
README, "Simplified kgbench scoring"), run in the scorer's own env (`uv sync --extra kgbench`).

Default budget 2M tokens per collection (resume included). Details: `services/paper-factory/src/paperfactory/kgbench/README.md`
and `CONTRACT.md`; results in `reports/final/scientific_richness.md` and `simplification_results.md`; reference
collection `runs/kgbench/simplified_legal_003_fixed`.

### Older number-corpus generator (`paperfactory.grow`)

It built the current `webis100` corpus that the research agent is judged on. kgbench does not import it.
On 10 Dec 2026 `data/dataset/webis100` and `data/seed/webis100` are not on disk (only `webis`, the first 20 papers).

```
world.py  (fact table: systems, benchmarks, settings, numbers made by code; seed 11)
   |  per group of sections
   v
LLM write   (prompt write-sections-v2; the model writes with number tokens, never numbers)
   v
code problems()  --fail-->  LLM repair (repair-sections-v1, once)  --> code cuts stray sentences --> fallback text
   v
LLM verify  (verify-claims-v1: a separate call checks each claim against the facts; code cuts flagged sentences)
   v
assemble    (tokens -> numbers, tables via render.py, spans recorded; check text[span] == shown)
   v
public: data/dataset/webis100/P*/paper.md        private: data/seed/webis100/ (facts.jsonl, questions, gold)
```

Corpus `webis100`: P1-P20 old Webis-style papers, P21-P100 grown as 16 research lines of 5 papers
(user study, method 1, method 2, comparison, notebook). P21-P40 = practice area, P41-P100 = test area.
4,868 facts, 296 tables (pipe, HTML, flat), some rows damaged on purpose (fused cells, shifted cells).
Writer: `claude-haiku-5-5`. `grow/write.py` takes an optional `progress` callback (used by the live UI).

Answer keys: `paperfactory.grow check-authored` turns authored questions (`data/seed/webis100/authored/`) into
`questions/<set>.questions.jsonl` and `<set>.gold.json` by code over `facts.jsonl`.

## 2. EVQA research agent (`backend/evqa/research`, `python -m evqa.research`)

```
A  structure.py   read every paper into sections, paragraphs (numbers with offsets), tables (rows, cells,
                  header levels, broken rows marked), figures
B  index.py       BM25 search + exact find; start context: top hits, 2 tables, 3 texts
C  agent.py       loop, one model call per turn (prompt investigate-v6 = HEAD + LOOK); at most 8 turns,
                  4 tool calls per turn
D  tools.py       search, find, outline, read, raw
E  execute.py     checked computing: value, difference, extreme, filter, count, list, trend; every number is a
                  reference (P4/T2/r3c2, P4/T2/r4x3 broken row, P4/p17#2 paragraph) resolved by code to the
                  exact characters; checks incl. "other reports of the same thing" (must be used or dismissed
                  with a reason), comparable values, scope declared, evidence was read
F  _finish        accept: use a computed result / say none (absent) / give points; turn limit -> exhausted
G  output         status, sentence, values, names, evidence spans, trace, cost
```

Modes: `execute` (default, system N) and `free` (the model answers in its own words: system F). `--turns 1`
gives the one-call versions (N1, S). Scoring is separate and never seen by the agent.

Known gap (issue #19): a number cited from a paragraph carries no subject name, so "which one?" questions can
end with an empty name. Paragraph-number records: `execute.py`, `resolve()`.

## 3. Web app and UI

The UI (`frontend/`, React + Vite + shadcn/ui) is a normal app: a sidebar with seven pages, cards and tables.
Collections and Evaluation show the current system (kgbench); Papers, Questions, Scores and New papers belong to
the older number-only corpus and say "nothing here" when that corpus is not on disk.

| Page | Route | Reads |
|---|---|---|
| Collections | `/collections`, `/collections/<run>` | `GET /api/kgbench/collections[/<run>]`: status, idea, papers, questions; `GET /api/kgbench/collections/<run>/gold`: private gold with the ledger's evidence offsets (highlighted in the paper text) |
| Evaluation | `/evaluation`, `/evaluation/<run>` | `GET /api/kgbench/evaluation`, `/api/kgbench/collections/<run>/evaluation`: answers of N and PaperQA2 per question with the scorer's results; "not run yet" when no files exist |
| Papers | `/papers`, `/papers/<corpus>/<paper>` | `GET /api/library/corpora`, `/api/library/<corpus>/papers[/<paper>]`: paper.md plus the planted numbers with their character spans (highlighted in the text) |
| Questions | `/questions` | `GET /api/library/<corpus>/questions[/<set>]`: question sets with gold (type, answer, deciding facts, links into the paper) |
| Ask | `/ask` | `POST /api/research/ask {"question"}` -> job id; `GET /api/research/ask/{id}`: answer, cited evidence (opens the paper at that span), steps, checks |
| Scores | `/scores` | `GET /api/library/scores/run1`: `runs/research/test/run1/scores.json` and `scores.md` |
| New papers | `/new-papers` | `GET /api/requests`, `POST /api/requests/check`: a request form (`paperfactory/grow/request.py`) |

- `backend/webapp/kgbench_api.py`: read-only over `runs/kgbench/<run>/` (`public/` papers and questions, `private/`
  manifest, idea, gold, ledger) and the evaluation files (`<run>/downstream/`, `runs/kgbench/heldout_eval/<name>/`:
  answer records and score reports, found by their content). No model call, no write. Gold and scores are private
  evaluation material: only these inspection pages call it, never an answering system. A run without a manifest
  is "in progress"; missing files give empty parts, not errors.
- `backend/webapp/library_api.py`: read-only; corpora are `webis100` and `grow50` (when under `data/dataset/`).
  Facts and gold come from `data/seed/`; only the Papers, Questions and Scores pages call it.
- `backend/webapp/research_api.py`: runs system N; jobs saved to `runs/research/live/`. The Ask page calls nothing
  else, so no gold is near the answering system.
- `backend/webapp/request_api.py`: `request.validate`, then a plan-only `world.build(..., requests=(form,))`;
  returns the problems or "all N answers hold"; can save the form to `data/seed/grow50/requests/<id>.json`.
  It never writes a paper and calls no model.
- Binds 127.0.0.1, loopback host names only (`backend/webapp/guard.py`). `webapp serve` serves `frontend/dist`
  (`npm run build`); new backend routes need a server restart.

## 4. Older parts still in the repo

The fixed pipeline `evqa run` (spec, find, columns, extract, link, answer; `configs/evqa/`) with its API
(`/api/evqa/*`), the live paper writer (`backend/webapp/paper_api.py`, `POST /api/paper/write`, writes only to
`runs/story-live/`) and the medical guard set (`backend/evqa/guard/medical/`). Not the system under test and not
used by the UI; kept because tests and scripts use them. The story screens and the Workbench were removed on
9 Dec 2026; `experiments/research-eval/export_story.py` still writes its bundle to `frontend/public/story/`.
