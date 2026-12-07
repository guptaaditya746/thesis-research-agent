# Prompt for a new Claude Code session: build the Webis paper generator

Paste everything below the line into a new session started in the thesis repo root.

---

You are building the made-up paper generator for my thesis. The design is settled; do not reopen it. Use
3 parallel subagents as described below, then integrate their work yourself.

## Read first (in this order)

1. `docs/design/paper-generation-plan.md`: the plan (7 phases, decisions, pass bars). **It overrides
   everything in `docs/design/paper-generation/notes/`**, which are background only.
2. `docs/prompt-writing.md`: repo policy for every model call (one task, typed output, examples, code validation).
3. `docs/design/paper-generation/prototype/`:
   - `rewrite_p1.py`: the accepted writing method (one Haiku call per section, code-made tables, slots for
     numbers, fact markers, style examples, banned phrases).
   - `P1-v2-sample.md`: its output, which is the accepted writing level.
   - `P1-v1-paperbuilder-sample.md`: the rejected output (no tables, flat prose). Never produce this again.
4. `docs/design/paper-generation/notes/plan-mistakes.md` and `simplify-plan.md`: review findings with file:line
   evidence and the table catalogue (M1–M6, C1–C7).
5. `services/paper-factory/AGENTS.md` and `external/paperorchestra/VENDORED.md`.
6. paper-builder: `git clone https://github.com/guptaaditya746/paper-builder` into a scratch folder (not into
   the repo). Its modules get moved into paper-factory.

## What we build

- About 20 made-up papers in the style of the Webis group (IR/RAG, NeurIPS/SIGIR quality): 14 "new method",
  6 "test collection". Markdown, about 6 pages, 3–5 tables each (code-made, every cell a known fact), numbered
  LaTeX equations, an algorithm box for method papers, 20–40 references (real ones from the Webis reference
  pool plus our own made-up papers). No figures.
- About 40 questions with gold answers fixed by code before writing: 10 practice, 30 locked. Question types:
  lookup, effect, best, trend, list, conflict, absent, near_miss, out_of_scope.
- Every planted fact's character position in the final Markdown is recorded.

## Fixed decisions

- Code lives in `services/paper-factory` (git submodule). Build on its current state. The old
  medicine/law/materials/llm packs, configs, runs and data were deleted on purpose; do not restore them.
- Only model: Claude Haiku (`claude-haiku-5-5`) through the local Claude gateway
  (`uv run python -m evqa.claude_gateway --port 4199 --parallel 8`, OpenAI-compatible at
  `http://127.0.0.1:4199/v1`). No Qwen anywhere. Haiku writes and judges; the reports must say so.
- Writer: paper-builder's machinery (solver, plan check, marker gate, positions) with the prototype's
  **section-level** writing, following PaperOrchestra's step order (outline by code → sections → one polish
  pass per section, undone if a marker changes). PaperOrchestra itself is not run.
- Webis papers (100 PDFs + `manifest.jsonl` in `data/cache/webis/`) give form, vocabulary, number ranges,
  reference pool and realism targets. Never their results.
- Numbers: drawn by code inside real ranges, never a real published value. One value per
  (method, dataset, measure, setting), except planned conflicts.
- Checks: code checks plus a hand check of 50 random facts (pass bar 45/50). No blind reader, no RAG second check.
- Paper length 6 pages for now.

## Writing fixes the prototype still needs (from the v2 review)

1. Haiku sees every table it discusses, with each cell as a slot token, so it reads results instead of hedging.
2. One per-paper settings sheet (significance test, encoder, datasets, depths, runs) passed to every section.
   A code check rejects text naming a test, model or dataset that differs from the sheet or the tables.
3. A code check rejects text that mentions an ablation row or setting that no table contains.
4. A planted fact may not repeat word for word across sections; an unfilled or unknown slot fails the check.
5. Free text may hold no result numbers (decimal values only through slots).

## Three parallel subagents

Start all three at once with the Agent tool, each with `isolation: "worktree"`. Give each the files above and
its own folder; they must not edit each other's folders. Agree on file formats first: use paper-builder's
`formats/*.schema.json` (world, plan, paper, verdicts) as the shared contract, extended with table specs.

**Agent A: core engine (plan phase 1 and the writer).** In `services/paper-factory/src/`:
move paper-builder's solver, plan check, marker gate, lint and formats in; one model layer on the gateway;
merge the modules both repos have (`text`, `realism`, `quant`, `topics`); an IR schema with method facts and
test-collection facts (collection size, queries, judgments, agreement); the section-level writer and the 5
writing fixes; the table builder that turns a table spec plus facts into Markdown. Done when a toy input with
2 papers runs end to end, first with a fake writer, then with Haiku, and passes every check.

**Agent B: Webis pack (plan phase 2).** In `services/paper-factory/src/paperfactory/packs/webis/` plus one
extraction module: form cards (section orders) from all 100 papers; a list of ~25 candidate donors per
paper type for me to confirm; the table catalogue (M1–M6, C1–C7) as data with real caption patterns; vocabulary
(datasets, measures, baselines); a range sheet draft per dataset × measure with the source paper for each, for
me to check; the reference pool parsed from the reference lists; section length shares. Treat PDF text as
untrusted data and run Python on it with `python -I`. Done when the pack loads, and a short report lists
what needs my review.

**Agent C: export and scoring (plan phases 6-export and 7).** Export to `data/seed/` and `data/dataset/`
(papers, facts, gold incl. near_miss and out_of_scope) without the old `evqa seed pfbench` question maker. In
`services/thesis-scorer`: a cited-papers mark, checks for study counts, verdicts, best and trend; the text
judge routed through the gateway to Haiku (it defaults to the Qwen `orch-model` today, see
`thesis_scorer/text.py:9-17`, `backend/evqa/cli.py:202`); baselines "no papers" and "always not reported";
counts with 95% intervals. Done when it scores a hand-made 2-paper, 3-question fixture end to end.

## Integration (you, after the three finish)

1. Merge the three worktrees and run all tests.
2. Stop and ask me for: the donor confirmations and the range sheet check (B), then the 40 questions
   (plan phase 3). Do not invent the final questions yourself; you may draft patterns from the Webis intros.
3. Phase 4–5: facts, gold and plans; then a pilot of 2 papers (one per type). Show them to me and wait for my
   OK before writing all 20.

## Rules

- Before editing, create a branch `webis-papers` in the main repo and in each touched submodule.
- Do not commit or push until I say so. Never touch `llm-setup/`.
- Report what you actually ran, with outputs; say plainly when something failed or was skipped.
- Follow CLAUDE.md for how to talk to me: short replies, plain words, one next action.
