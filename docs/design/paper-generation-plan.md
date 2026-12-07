# Paper generation: build plan (draft, 7 Dec 2026)

Design: https://claude.ai/artifact/6pJGjK5332bmekcr2Fzc3P (facts first). Built so far: the Webis pack (phase 2, partly) and the core engine (phase 1, partly).
Follow [Prompt writing and verification](../prompt-writing.md) for every model call: one task, typed output,
examples, code validation.

## What we build

- About 20 made-up Webis-style papers: 10 new method, 4 test collection, 2 empirical comparison, 2 user study, 2 shared-task notebook (decided 7 Dec). Markdown, about 6 pages each.
- About 40 questions with gold answers fixed before writing: 10 practice, 30 locked until the final run.
- Every fact's position is recorded. Every number and every table cell is a known fact.
- Papers: Claude Haiku through the Claude gateway. It writes, and it judges text answers. Sonnet only makes building blocks (see below).

## How a paper is written

Section writer, following PaperOrchestra's step order. PaperOrchestra itself is not run; its
writing prompts may be borrowed.

1. Outline: code, from one real Webis paper's section order (form card).
2. Sections: Haiku writes one section per call around number slots (`{R41}`); code checks it, Haiku repairs at most twice.
3. Polish: one Haiku pass per section, undone if any marker changes.
4. Code fills numbers and citations, removes markers and records positions. Free paragraphs may hold no digits.

Why not PaperOrchestra itself: it has no marker support, reads literal numbers from its log, makes its own
outline by a model call, and writes a whole paper per call (`external/paperorchestra/methods/paper_writer.py:98-112`).

## Difficulty (added 7 Dec 2026)

Why: in the toy paper P1 the value 0.712 appears 4 times, each in a sentence that also names the method, dataset,
measure and depth, so a plain word search finds it. Real papers hide facts more. Each fact a question needs gets
one planned level, and code checks the finished paper keeps to it.

| Level | How the fact appears | Code check on the finished paper |
|---|---|---|
| D1 plain | one sentence holds the value, method, dataset and measure | that sentence exists |
| D2 table only | the value is only in a table cell; text may name the method, not the value | the value string appears only inside table rows |
| D3 split | the value is in a table or sentence, but its dataset or setting is stated only elsewhere (caption, setup section) | no sentence or table row holds both the value and the dataset or setting |
| D4 relative | the text gives only a difference ("+2.3 points over monoT5"); the value must be worked out from another stated value | the value string appears nowhere; the difference and the other value do |

- D2–D4 papers may also name the method by an alias ("our model", an abbreviation); the plan lists allowed aliases.
- Aim for a mix of about one quarter per level, within practice and within locked.
- Scores (phase 7) are reported per level as well as overall.

## More types and more variety (added 7 Dec 2026, draft)

- **Five paper types.** Kept: new method, test collection. Added (seen among the 57 Webis papers typed "other"):
  empirical comparison (many existing systems, no new method; e.g. `kiesel-2021-empirical-comparison-web`),
  user study (people use a system; e.g. `zelch-2024-user-study-acceptance`), shared-task notebook (a team's runs at
  TREC/CLEF/Touché; e.g. `reimer-2022-grimjack-touche-2022`). More types later.
- **Real Webis values stay** as the measuring stick; synthetic items are added beside them, each marked
  `"origin": "synthetic"` (real ones `"origin": "webis"`).
- **Neutral ids.** Pack files use `W001`–`W100` instead of real paper names; one private map file keeps
  `W001 → real id` so range sources stay checkable.
- **Variety makers: Sonnet subagents** (one each for form cards, table shapes and captions, names, ranges,
  references). They make building blocks only, never papers or gold. Every item passes a code check (schema, no
  real published value, no real author with a made-up title). The report says a second model made these.
- Papers are still written by Haiku.
- **Form cards (decided 7 Dec).** The 57 real cards typed "other" are not used. Sonnet makes new cards for all five
  types (about 10 per type). The 43 real cards (30 method, 13 test collection) stay as the measuring stick: a code
  check keeps each new card's section shares inside the real spread and its intro, results and conclusion in place.
- **Vocab and ranges are made up too (decided 7 Dec).** Dataset, method and baseline names may be invented (a model
  cannot then answer from memory). Measure and test names stay real (nDCG@10, paired t-test). Each range only has to be
  believable; it need not come from a real paper. Where a real dataset name is kept, the forbidden list still blocks
  real published values for it.
- These are built during implementation (phases 2 and 4), not as a separate step first.

## Phases

| # | Phase | Who | Output | Done when |
|---|---|---|---|---|
| 1 | Setup: move paper-builder's modules into `services/paper-factory` (solver, plan check, paragraph writer, marker gate, lint); one model layer on the Claude gateway; merge the modules both have (`text`, `realism`, `quant`, `topics`); IR schema with method facts and test-collection facts | code | toy input runs end to end, first with the fake writer, then with Haiku | both runs pass the marker gate |
| 2 | Webis pack: form cards (section orders) from all 100, ~25 donors tagged method or test collection, table catalogue (M1–M6, C1–C7), vocabulary, reference pool, section length shares | code + you (about half a day) | `packs/webis/` | 25+ tagged donors; 5 form cards checked by hand |
| 3 | Questions: write and approve 40; mark 10 practice, 30 locked | you + lint | `questions.yaml` | lint passes; all 40 approved |
| 4 | Ranges, facts, gold, plans: number ranges for the datasets and measures the questions use (drawn inside the range, never a real value); solver; near-miss and background facts; not-reported facts; one donor layout and 3–5 catalogue tables per paper; a difficulty level (D1–D4) per question fact | code + you (ranges) | `facts.jsonl`, `gold.jsonl`, `plans/*.json` | gold recomputes from facts; one value per setting, except planned conflicts; no two papers share a layout; at most 6 questions per paper; level mix about one quarter each |
| 5 | Pilot: 2 papers, one of each type | Haiku + code + you | 2 papers | all markers present; free text has no digits; you accept style, tables and length |
| 6 | Write all 20, check, export: code checks; not-reported search over every sentence where the method and dataset names meet; realism counts (same text extraction on both sides); closed-book test; your hand check; export papers and gold (including near_miss and out_of_scope) to `data/seed` and `data/dataset` without running the old `pfbench` question maker | Haiku + code + you | papers, positions, `checks.json`, exported benchmark | every paper passes or is rewritten once; data pass bars below hold |
| 7 | Scoring and report: add to thesis-scorer a cited-papers mark and checks for study counts, verdicts, best and trend; judge through Haiku; you hand-label the 40 answers; run your system and the baselines (no papers; always "not reported") | code + you | `scores.json`, `report.html` | counts with 95% ranges; judge agreement reported |

## Pass bars for the data (phase 6)

- 100% of the facts questions need are found at their planned place.
- 100% of those facts pass their difficulty check (D1–D4).
- Hand check: at least 45 of 50 random facts right; every wrong fact is fixed in its paper.
- Closed-book: at most 2 of ~30 answerable questions answered right without papers.
- Realism: simple counts inside the middle 90% of the 100 Webis papers.

Your system's scores (phase 7) are findings, not a gate. It only has to beat the two baselines.

## Decided (7 Dec 2026)

1. Code lives in `services/paper-factory`, built on its current state; old medicine/law/materials/llm material is removed.
2. Papers and judging: Haiku. Sonnet makes building blocks only (7 Dec). No second-model verifier; the report says the writer and the judge are the same model.
3. No RAG second check.
4. Writer: section by section with PaperOrchestra's steps.
5. Hand check: 50 random facts, bar 45. Questions: 10 practice, 30 locked. Length: 6 pages for now.
6. Gold answers are worked out by code from the fact table; the user writes only the questions.
7. Each question fact has a difficulty level D1–D4 (see Difficulty); scores are reported per level.

## Done (7 Dec 2026)

Old material removed (not committed): paper-factory's field, form and topic packs, genres, configs and runs;
the data submodule's old seeds, datasets and reports. Kept: `seed/schema`, `seed/vocab`, `seed/examples`,
`data/cache` (includes the Webis corpus). Code that read the removed files (paper-factory tests,
`evqa seed pfbench`, `packs.py render_template`, `write.py`) fails until phase 1 replaces it.
