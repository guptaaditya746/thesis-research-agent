# thesis-research-agent

EVQA: a research agent that answers questions over a set of research papers and backs every number it gives
with the exact characters it read. It is judged on made-up (synthetic) papers whose true facts are known.
Numerical answer keys are made by code, never by a model; in a kgbench collection Haiku writes the semantic gold
and code checks every evidence reference against the private ledger. How it works: `docs/architecture.md`.
How it is judged and the latest results: `docs/evaluation.md`.

## The parts

```
services/paper-factory --writes papers + gold--> data/  (corpus webis100 from the older grow/)
                                                             |  papers only (no facts, no keys)
                                                             v
                           backend/evqa/research (the agent)  --answers-->  experiments/research-eval/score.py
                           baselines/ (PaperQA2, long context) --answers--^          (key made by code from the facts)
                                                             |
                                                             v
                                       frontend/ (web UI) + backend/webapp (API)

services/paper-factory (kgbench) --one idea--> runs/kgbench/<run>/public  (papers, questions.json)
                                               runs/kgbench/<run>/private (gold, ledger, manifest: never shown to a system)
                 answers of any system (one JSON per question) --> services/thesis-scorer `score-kgbench`
```

| Path | What |
|---|---|
| `backend/evqa/research/` | the research agent: reader (`structure.py`), search (`index.py`), loop (`agent.py`), tools, checked computing (`execute.py`) |
| `backend/webapp/` | FastAPI for the web UI: kgbench collections with papers, questions, private gold and the evaluation of N and PaperQA2 (`kgbench_api.py`, read-only over `runs/kgbench/`); start and watch a generation (`generate_api.py`); run N and PaperQA2 and score them (`systems_api.py`, calls `experiments/kgbench-eval/`); background jobs (`jobs.py`); older `/api/evqa` routes kept for tests |
| `experiments/kgbench-eval/` | the evaluation pipeline for kgbench collections: build the public library, run N and PaperQA2, adapt, score (`run_eval.py` runs all steps) |
| `experiments/research-eval/` | run all systems (`run_set.sh`), score (`score.py`), hidden-row tests (`controlled.py`), export for the UI (`export_story.py`) |
| `experiments/compiler-eval/` | the comparison systems A (simple answerer) and L (older compiler) |
| `services/paper-factory/` (submodule) | writes the synthetic papers and benchmarks. Main generator: `paperfactory.kgbench` (knowledge-guided, with an audit); the older `paperfactory.grow` (numbers from code) built `webis100` |
| `services/thesis-scorer/` (submodule) | scores answers against gold. For a kgbench collection: `score-kgbench`, `compare-kgbench`, `audit-kgbench` (its README, "Simplified kgbench scoring"); needs its own env: `cd services/thesis-scorer && uv sync --extra kgbench` |
| `data/` (submodule) | `dataset/webis100/P*/paper.md` (what systems may read), `seed/webis100/` (facts, questions, answer keys: never shown to a system). On 10 Dec 2026 only `webis` (the first 20 papers) is on disk; `webis100` is not |
| `baselines/` (submodule) | PaperQA2 and long-context baselines, own uv env |
| `frontend/` (submodule) | the web UI: Generate, Collections, Run systems, Evaluation (`src/pages/`) |
| `llm-setup/` (submodule) | admin-approved model serving setup: read-only |
| `runs/` | every run's raw outputs; `runs/kgbench/<run>/` = kgbench collections; `runs/case-study-old/` = the printed case study |
| `thesis-writing/` | thesis chapter drafts |
| `docs/` | `architecture.md`, `evaluation.md`, `prompt-writing.md`, `cluster-llm-operations.md`, `history.md`; `archive/` = old notes, never edited |

The older fixed pipeline (`evqa run`: spec, find, extract, answer; `configs/evqa/`) is still in `backend/evqa/`.
It is no longer the system under test and the UI no longer shows it.

## Setup and run

```bash
git submodule update --init --recursive
source ops/local-venv.sh                       # Python env on the node's local disk; optional, ~2x faster
uv run pytest -q                               # tests; no model needed
cd backend && uv run python -m evqa.research --questions-file ../data/seed/webis100/questions/dev.questions.jsonl --out /tmp/r --qids d01
bash experiments/research-eval/run_set.sh test data/seed/webis100/questions/test.questions.jsonl data/seed/webis100/questions/test.gold.json 1
cd backend && uv run webapp serve --port 8080  # UI at http://127.0.0.1:8080 (build frontend/dist first)
(cd services/paper-factory && uv run python -m paperfactory.kgbench.generate --idea "..." --out ../../runs/kgbench/RUN)   # new collection (Haiku calls)
(cd services/thesis-scorer && uv run --extra kgbench thesis-scorer score-kgbench ../../runs/kgbench/RUN ANSWERS_DIR --out report.json)
```

The two `webis100` lines need `data/dataset/webis100` and `data/seed/webis100`, which are not on disk on 10 Dec 2026.

Model: `claude-haiku-5-5` only, through `backend/evqa/llm.py`. `EVQA_MAX_CALLS` caps calls in parallel (50 for
big runs). Every call is cached in the run folder (`EVQA_LM_CACHE`), so a run can be replayed.

- Safety: the web app binds 127.0.0.1 and accepts loopback host names only (`backend/webapp/guard.py`).
- Secrets live in `.env` files, are read from the environment only, and are never printed, logged or committed.

Rules for agents: `AGENTS.md`, `CLAUDE.md`. Supervisor's feedback: `.claude/skills/tim/`.
