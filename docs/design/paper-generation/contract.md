# Shared file contract for the Webis paper generator (7 Dec 2026)

Agreed before the three parallel builds (A core engine, B Webis pack, C export + scoring). The plan
(`docs/design/paper-generation-plan.md`) decides content; this file only fixes shapes and ownership.

## Base schemas

paper-builder's `src/paperbuilder/formats/{world,plan,paper,verdicts}.schema.json` are the base. Agent A copies
them to `services/paper-factory/src/paperfactory/formats/` (with `formats.validate(obj, name)` returning a list of
plain-word errors) and adds the new schemas below there. Until merge, B and C read the paper-builder originals and
this file. Every new JSON file carries `"format": "<name>-1"`.

## World extensions (A owns the schema)

- Entity kinds for IR: `method`, `baseline`, `dataset` (collection), `measure`, `encoder`, `test` (significance test).
- Result fact (unchanged shape): `{id: R<n>, study, about, measure, value, spread, unit, without, decimals}` plus
  `setting`: dict of named setting values (e.g. `{"depth": 100, "split": "dev"}`). Rule: one value per
  (about, dataset, measure, setting) across the world, except facts listed in a question's planned `conflict`.
- Facts a question needs carry `difficulty`: `D1` plain | `D2` table only | `D3` split | `D4` relative (added 7 Dec;
  levels and their code checks in the plan's Difficulty section), and optional `aliases: [str]` for D2–D4.
- New fact kind `collection`: `{id: F<n>, kind: "collection", paper, entity (dataset id), field, value, unit}` with
  `field` in `documents | queries | judgments | judgment_depth | agreement_kappa | label_levels | label_share`
  (`label_share` uses `setting: {"label": "2"}`).
- Facts may carry `role: "not_reported"` with `{about, measure, dataset}`: the world states this pair is absent
  from every paper (gold for absent questions; checked by a search, never written).

## Table spec (`table.schema.json`, new)

```json
{"format": "table-1", "id": "T2", "paper": "P3", "catalogue": "M2",
 "caption": "Ablation of FlexRank on TREC DL 2019 (nDCG@10, mean of 5 runs).",
 "columns": [{"name": "Variant", "align": "left"}, {"name": "nDCG@10", "align": "right"}],
 "rows": [[{"text": "FlexRank (full)"}, {"fact": "R12", "field": "value"}],
          [{"text": "– stopping loss"}, {"fact": "R13", "field": "value"}]],
 "notes": "Best value in bold.", "bold": [[0, 1]]}
```

A cell is `{"text": ...}` (a label: entity name, setting value from the sheet) or `{"fact": id, "field": f}`
(a number, rendered by code with the fact's `decimals`). No free numbers in `text` cells except setting values
that appear in the settings sheet. The writer sees each fact cell as its slot token `{R12}`.

## Settings sheet (`settings.schema.json`, new; one per paper)

`{"format": "settings-1", "paper": "P3", "significance_test": "paired t-test", "alpha": 0.05,
"correction": "Bonferroni"|null, "encoder": "...", "first_stage": "BM25", "datasets": [ids], "measures": [ids],
"depths": [100], "runs": 5, "hardware": "..."|null, "ablations": ["- stopping loss", ...]}`. Every section call
gets it; a code check rejects text naming a test, encoder, dataset or ablation not in the sheet or the tables.

## Plan (extends `plan.schema.json`)

Adds `type: "method" | "collection"`, `donor` (Webis paper id from B's form cards), `tables: [table ids]`,
`equations: int`, `algorithm: bool`, `references: [ref ids]`. Sections follow the donor's form card order.

## Pack files from B (`services/paper-factory/src/paperfactory/packs/webis/`)

- `forms.jsonl`: `{"format": "form-1", "id": <webis id>, "type": "method"|"collection"|"other",
  "sections": [{"title": str, "kind": "intro|related|method|setup|results|discussion|limitations|conclusion|collection|analysis|other", "share": float}],
  "pages": int|null, "tables": int, "equations": int, "algorithm": bool, "checked": false}`
- `donors.json`: `{"method": [ids ~25], "collection": [ids ~25]}` (candidates; Aditya confirms).
- `catalogue.json`: `{"M1": {"name", "type", "columns_pattern", "row_kinds", "caption_patterns": [real examples with source id], "facts_needed"}, ...}` for M1–M6, C1–C7.
- `vocab.json`: `{"datasets": [{"name", "aliases", "kind"}], "measures": [...], "baselines": [...], "encoders": [...], "tests": [...]}`.
- `ranges.jsonl`: `{"dataset", "measure", "low", "high", "n", "sources": [{"paper": id, "value", "page"}], "checked": false}`.
  Real values are kept only here as evidence for ranges; the generator never prints them (code check by A).
- `references.jsonl`: `{"id", "authors", "year", "title", "venue", "source_paper"}` (deduplicated).
- `lengths.json`: section length shares by kind and type (median, p5, p95), plus realism counts (words, tables,
  equations, references per paper) with p5/p95.
- `load_pack()` in `paperfactory.packs.webis` returns all of the above, validated.

## Export (C owns; writes, never reads A's internals beyond the world/paper schemas)

- `data/seed/webis/`: `papers/<P>.md`, `papers/<P>.json` (paper schema: text, spans with char positions),
  `world.json`, `facts.jsonl`.
- `data/dataset/webis/`: `questions.jsonl` `{"id", "split": "practice"|"locked", "type": "lookup|effect|best|trend|list|conflict|absent|near_miss|out_of_scope", "question", "papers": [P ids], "facts": [fact ids]}`
  and `gold.jsonl` `{"id", "type", "answer": {...type-specific...}, "not_reported": bool, "papers": [...], "facts": [...]}`.
  Gold answer shapes: lookup `{value, unit, measure, dataset, about}`; effect `{verdict: "improves|worsens|no_difference", delta}`;
  best `{winner, value, runner_up}`; trend `{direction: "up|down|flat", points: [[x, value]]}`; list `{entities: [...]}`;
  conflict `{values: [{paper, value}]}`; absent/near_miss/out_of_scope `{not_reported: true}` (near_miss adds `near: fact id`).

## Ownership (no agent edits another's folder)

- A: `services/paper-factory/src/` except `paperfactory/packs/webis/`, `paperfactory/webis_extract.py`,
  `paperfactory/export/`.
- B: `paperfactory/packs/webis/`, `paperfactory/webis_extract.py`, its tests under `paperfactory/packs/webis/tests/`.
- C: `paperfactory/export/` (with its tests inside), `services/thesis-scorer/`, `backend/evqa/cli.py` (judge default only).

Model: only `claude-haiku-5-5` via the Claude gateway at `http://127.0.0.1:4199/v1` (OpenAI-compatible).
