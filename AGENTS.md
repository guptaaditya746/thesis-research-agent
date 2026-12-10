# Repository instructions

- **Prompts.** For prompt creation, prompt changes, model workflow design, or diagnosis of LLM behavior, read and
  follow [Prompt writing and verification](docs/prompt-writing.md) before editing: atomic tasks, explicit inputs
  and outputs, examples, deterministic validation, separate generation and verification. A prompt change needs a
  new practice run before any test run.
- **Model.** `claude-haiku-5-5` only (no Qwen, no other model) unless the user says otherwise.
- **Paper number traceability.** Verify that every published number matches its recorded source or can be
  reproduced from its recorded inputs. In the three-paper workflow, record source artifacts in `world.json`
  and map them to their locations in the final papers in a private ledger.
- **Generator.** `paperfactory.kgbench` is the main paper-and-benchmark generator; `paperfactory.grow` and `paperfactory.idea` are older tools.
- **Answer keys.** Numerical answers are computed by code. In the knowledge-guided generator
  (`paperfactory.kgbench`) Haiku writes semantic gold (reference answer, required propositions, evidence sets);
  code checks every evidence reference against the private ledger and a blind Haiku call validates it.
- **Synthetic only.** The system is judged on the made-up papers in `data/dataset/webis100/`. No real-PDF parsing.
- **Keep keys out.** Nothing under `data/seed/` (facts, gold, authored questions) may reach an answering system.
  No benchmark names, system names or paper ids from the corpus in research prompts
  (`backend/evqa/tests/test_no_domain_words.py`).
- **Test set is frozen.** Hashes in `runs/research/test/freeze.sha256`. Do not tune on test questions.
- **Secrets.** Never print, log or commit secrets (`.env`, `llm-setup/.env`). Read them from the environment only.
- **`llm-setup/`** is the admin-approved model serving setup: read-only.
- **Old docs.** `docs/archive/` is history: never edit it.
