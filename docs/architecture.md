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

System N was rewritten on 10 Dec 2026: no index, a frozen protocol (optional), and a log of every text the model is
shown. Design and run commands: `docs/system-n-redesign.md`. The original N (BM25, `execute` mode, 50 turns) is in
git `8d30b50cd`.

```
question ─► [protocol stage]  optional, no corpus tools:  autonomous: none | llm-protocol | human | sim-junior
                 │ frozen protocol (json, sha256)
                 ▼
            [engine]  one loop, one Haiku call per turn, up to 4 tool calls per turn
               tools: list_documents, outline, search (ripgrep / fuzzy, no index), read, calculate, submit_answer
               every text shown ─► exposure ledger (E1, E2 ...: document, lines, characters)
                 ▼
            answer: text, status, claims -> E-ids      checked by code (ids exist, numbers appear in the cited text)
                 ▼
            eval-record-v1 ─► adapt_n.py ─► thesis-scorer
```

| Module | Job |
|---|---|
| `corpus.py` | loads `*/paper.md` read-only; aliases D1..Dn; sha256 per file; refuses roots with private/gold/ledger |
| `search.py` | ripgrep (literal, regex) and RapidFuzz (fuzzy) on demand; results round-robin over documents |
| `ledger.py` | exposure ledger: one E-id per distinct span shown |
| `tools.py` | the six tools; `calculate` checks that each input number appears in its E-id's text |
| `protocol.py`, `simulated.py` | protocol-v1: draft, freeze, terminal dialogue; a model playing a junior researcher |
| `engine.py` | loop, budgets (calls, tools, tokens, chars, seconds), answer reserve, repeat guard, termination reason |
| `prompts.py` | agent prompt `explore-v3` and protocol prompts |
| `record.py` | `eval-record-v1` and the scorer view (exposed or cited passages) |
| `structure.py` | Markdown parser for outline, tables, paragraphs (kept from the old N) |

Modes: `autonomous`, `llm-protocol`, `human` (`ask` only), `sim-junior`. Scoring is separate and never seen by the agent.
Removed: `index.py`, `execute.py`, `agent.py`.

## 3. Web app and UI

The UI (`frontend/`, React + Vite + shadcn/ui) is a normal app: a sidebar with four pages, cards and tables.

| Page | Route | Calls |
|---|---|---|
| Generate | `/generate` | `POST /api/generate {idea, papers, total_budget}` starts the generator; `GET /api/generate/{id}`: the five stages with state, time, tokens so far and short previews; `POST .../cancel` |
| Collections | `/collections`, `/collections/<run>` | `GET /api/kgbench/collections[/<run>]`: status, idea, papers, questions; `GET /api/kgbench/collections/<run>/gold`: private gold with the ledger's evidence offsets (highlighted in the paper text) |
| Run systems | `/run` | `POST /api/systems/runs {collections, questions, systems}` starts N and/or PaperQA2 and the scoring; `GET /api/systems/runs/{id}`: every question per system (queued, working, answered, scored), answers, tokens, time; `POST .../cancel` |
| Evaluation | `/evaluation`, `/evaluation/<run>` | `GET /api/kgbench/evaluation`, `/api/kgbench/collections/<run>/evaluation`: answers of N and PaperQA2 per question with the scorer's results; "not run yet" when no files exist |

- `backend/webapp/kgbench_api.py`: read-only over `runs/kgbench/<run>/` (`public/` papers and questions, `private/`
  manifest, idea, gold, ledger) and the evaluation files (`<run>/downstream/`, `runs/kgbench/heldout_eval/<name>/`,
  `runs/kgbench/eval/<name>/`: answer records and score reports, found by their content). No model call, no write.
  Gold and scores are private evaluation material: only these inspection pages call it, never an answering system.
  A run without a manifest is "in progress"; missing files give empty parts, not errors.
- `backend/webapp/generate_api.py`: starts `uv run --no-sync python -m paperfactory.kgbench.generate --idea=...
  --papers N --total-budget T --out runs/kgbench/ui_<time>` in `services/paper-factory` as a background process (one
  at a time, 409 when busy), log in `runs/kgbench/<id>.log`. Progress is read from the files the generator writes
  (`private/stages/*.json`, `private/calls.jsonl`, `private/manifest.json`); the module's docstring lists what
  appears when. It works for any run folder, also one started by hand.
- `backend/webapp/systems_api.py`: writes `runs/kgbench/eval/run_<time>/request.json` and starts
  `experiments/kgbench-eval/run_eval.py` on it (one at a time). The systems are given the library's `public/` folder
  only (papers and question texts). PaperQA2 needs the GPU of the Slurm job (`WEBAPP_SLURM_JOB`, default 12195):
  `squeue` is asked, and when the job is gone PaperQA2 is switched off. The run's files have the layout the
  Evaluation page already reads, so a finished run shows up there as evaluation `run_<time>`.
- `backend/webapp/jobs.py`: the background jobs of both (own process group, alive check by pid and command line,
  SIGTERM to the group on Cancel, log tail with secrets hidden). Jobs survive a server restart.
- `experiments/kgbench-eval/`: the evaluation pipeline, copied from `runs/kgbench/heldout_eval/scripts/` and made
  to work for any collection: `build_library.py`, `run_n.sh` (evqa.research batch, autonomous or llm-protocol, default 24 turns), `run_pqa.sh`
  (PaperQA2 agent, Claude gateway on 127.0.0.1:4199, MiniLM embedding on the GPU via `srun --jobid=... --overlap`),
  `adapt_n.py` (N eval records to scorer records; `--cited` keeps only cited spans), `adapt_pqa.py`, `score_gpu.py`
  (thesis-scorer, one collection) and `run_eval.py`, which runs them in order and records progress in `job.json`.
  `score_many.py` loads the NLI model once and scores many collections (GPU: `srun --jobid=<job> --overlap --mem=0
  --cpu-bind=none -n1 -c8`); `score_gpu_model.py` is the shared GPU model class; `compare_subset.py` compares
  score files of several systems on the questions all of them answered.
- Binds 127.0.0.1, loopback host names only (`backend/webapp/guard.py`); a POST is taken from a loopback client
  only. `webapp serve` serves `frontend/dist` (`npm run build`); new backend routes need a server restart.
- Removed on 10 Dec 2026: the pages Papers, Questions, Ask, Scores and New papers of the older number-only corpus
  and their backend (`library_api.py`, `research_api.py`, `request_api.py`, `paper_api.py`).

## 4. Older parts still in the repo

The fixed pipeline `evqa run` (spec, find, columns, extract, link, answer; `configs/evqa/`) with its API
(`/api/evqa/*`) and the medical guard set (`backend/evqa/guard/medical/`). Not the system under test and not
used by the UI; kept because tests and scripts use them. The story screens and the Workbench were removed on
9 Dec 2026; `experiments/research-eval/export_story.py` still writes its bundle to `frontend/public/story/`.
