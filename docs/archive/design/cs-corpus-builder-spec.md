# Spec: a standalone builder of synthetic computer-science paper datasets

Prompt for Claude Code, written 27 Nov 2026 with Aditya after the meeting with Tim. It replaces corpus-builder-spec.md. This is a new, standalone repository: its own install, config, docs and output format. It does not depend on thesis-research-agent or the cluster setup at run time. Useful code from paper-factory is copied in (see "Reuse from paper-factory"), not imported, because paper-factory is tied to the thesis repo's paths and settings.

## Who uses it, and for what

Tim (supervisor) and Aditya. Tim wants to create paper datasets himself. So:

- The user writes questions and their answers in one input file; the tool builds a set of synthetic computer science papers in which exactly that evidence exists, at known places, and reports how well it worked.
- It must be usable without reading the code: one input file, one command, a README with a worked example, plain error messages.

Tim's requests this design answers (27 Nov, reported by Aditya): we must know where each claim goes in a paper; the question and answer come first. His written feedback (14 Oct) also asks for: ground truth first, then papers; controlled difficulty and variants; checking for unintended additions, omissions or contradictions; and papers whose authors overclaim.

## Field: empirical computer science in general, for now

Not tied to one subfield (not ML, RAG or LLMs specifically). The tool covers any CS paper that evaluates approaches by measurement: systems (latency, throughput), algorithms (runtime, memory), databases (query time), networking (packet loss), security (detection rate, false alarms), software engineering (bugs found), HCI (task time, error rate).

**The user declares the world's schema** (changed 27 Nov 2026): which kinds of things exist, their fields, and what one result is about. The code has no fixed list of kinds. A **subfield pack is a ready-made schema** (a documented data file, no code): kinds, fields, typical measures with units, ranges and direction, plausible names, and section habits. The user starts from a pack, adds to it, or writes a schema from scratch. First packs: systems, algorithms, security, software engineering, HCI.

Built into every schema:

| Built-in | Meaning |
|---|---|
| `paper` | authors, year, venue, sections; fields `year`, `venue` |
| `study` | one evaluation in one paper; fields `year`, `paper`, `runs` |
| the measure kind | the kind the schema names as `result.measure`; its entities must give `unit` and `better` (`lower` or `higher`) |

Example kinds a schema declares (the systems pack):

| Kind | Meaning | Example |
|---|---|---|
| approach | the thing proposed or tested; baselines are approaches too | AdaptiveCache, LRU |
| workload | benchmark, dataset, input set or user group | a web trace with 2M requests |
| measure | what is measured | p99 latency, ms, lower is better |
| condition | setting that changes results | 64 GB RAM, 16 cores |

Fact kinds (all papers' content about the world is one of these):

| Kind | Example |
|---|---|
| result | one number for one combination of the `result.about` kinds: AdaptiveCache, web trace, p99 latency, 16 cores: 12.4 ms (± 0.6 over 5 runs) |
| comparison | A beats B on W by 18% lower p99 latency (derived by code from two results) |
| ablation | removing component K from A raises latency by 9% (a result with the built-in field `without: K`; needs a `component` kind) |
| setup | a field value of an entity: W has 2M requests; 5 runs; 16 cores |
| citation | paper P cites paper Q for result R, agreeing or disagreeing |
| author claim | the authors' conclusion, e.g. "A is the fastest known", which may disagree with the data on purpose |

"Improves" always follows the measure's `better` (lower latency is better; higher detection rate is better).

Background facts (true, used by no question) are added so that finding the evidence stays a real task.

## Input: one file the user writes

```yaml
dataset: caching-demo
seed: 7

schema:
  base: systems                  # a ready-made schema (subfield pack); everything below adds to it
  kinds:                         # kind: its fields; type is text, number, count, fraction, year or a list of choices
    approach:  {fields: {family: text}}
    component: {fields: {part_of: approach}}       # parts of an approach, for ablations
    workload:  {fields: {requests: {type: count, range: [1e5, 1e7]}, read_share: fraction}}   # range optional
    measure:   {fields: {unit: text, better: [lower, higher]}}
    condition: {fields: {cores: count, ram_gb: number}}
  result:
    about: [approach, workload, condition]   # one result = one number for one of each of these ...
    measure: measure                         # ... on one measure (gives unit and which direction is better)

entities:                        # optional: name things yourself; anything not named is invented by code
  approach: [AdaptiveCache, {name: LRU, family: recency}]
  workload: [{name: read-heavy trace, read_share: 0.9}]
  measure:
    - {name: p99 latency, unit: ms, better: lower, range: [0.5, 200]}   # range of result values; optional
    - {name: throughput, unit: req/s, better: higher}
    - {name: energy per request, unit: mJ, better: lower}

defaults:                        # apply to every question unless it overrides them
  papers_per_question: 4
  background_share: 0.3          # share of statements no question uses
  difficulty: {explicit: 0.4, paraphrased: 0.2, distributed: 0.2, complex: 0.1, contradictory: 0.1}
  distractors_per_question: 2    # true near-miss facts aimed at the question
  years: [2015, 2025]

questions:
  - id: q1
    text: "Does AdaptiveCache reduce p99 latency compared with LRU?"
    about: {approach: AdaptiveCache, measure: p99 latency}   # any declared kinds; a name or {field: value}
    answer:
      op: compare                # compare | best | lookup | trend | list | count | conflict | absent | a plugin
      against: {approach: LRU}   # the other side: the about fields that change
      direction: mixed           # optional; derived from studies; lint checks it if given
      studies: {improves: 3, no_effect: 1, worsens: 0}
      pooled_change: {value: -18, unit: "%"}
    evidence_level: true         # no single paper may state the final answer
    overclaiming_papers: 1       # papers whose conclusion overstates their own numbers

  - id: q2
    text: "Which approach has the highest throughput on the read-heavy workload?"
    about: {workload: read-heavy trace, measure: throughput}
    answer: {op: best, among: approach, item: AdaptiveCache, margin_over_second: {value: 6, unit: "%"}}
    evidence_level: false        # one paper may state it

  - id: q3
    text: "What energy use per request did the 2019 study report?"
    about: {study: {year: 2019}, measure: energy per request}
    answer: {op: absent}         # the papers must make this unanswerable, on purpose
    papers_per_question: 2       # overrides the default
```

`about` names entities of declared kinds (built-in `study` and `paper` included), either by name or by field values (`{year: 2019}`). Several names must say how they combine: `{all: [A, B]}` (each of these) or `{any: [A, B]}` (one of these); lint rejects a bare list with that hint. Every name and field is checked against the schema and the entities; lint suggests the closest match for a typo.

**Ops.** The answer names one op from a small built-in library. Each op is documented in `docs/ops.md` with what it needs in `about`, its own keys, and the answer shape it expects; free-text answers are not accepted. Each op also knows how to solve (answer → facts) and how to recompute its answer from facts.

| Op | Own keys | Answer shape |
|---|---|---|
| compare | `against` (about fields that change) | `studies` counts, `pooled_change` {value, unit}, optional `direction` (improves, no_effect, worsens, mixed) |
| best | `among` (a kind) | `item`, `margin_over_second` {value, unit} |
| lookup | — (about fixes one result) | `value`, `unit`, optional `spread` |
| trend | `over` (default: study year) | `direction` (rising, falling, flat), `from`, `to` (years) |
| list | `of` (a kind) | `items` (names) |
| count | `of` (a kind) | `n` |
| conflict | — | `values`: the two disagreeing results [{value, unit}, {value, unit}] |
| absent | — | nothing: no paper reports it |

**compare.** The other side is `about` with only the `against` fields replaced; every other field is equal on both sides, and the solver makes paired results that agree on them. Lint rejects an `against` that changes nothing, changes the measure, or names a field that is neither in `result.about` nor `without`. Direction and `pooled_change` describe the `about` side relative to the `against` side. `direction` is derived from `studies`: `improves`, `no_effect` or `worsens` when every study agrees, else `mixed`; if the user gives it, lint checks it matches.

**Field types and ranges.** A field is `name: type` or `name: {type: ..., range: [lo, hi]}`. Without a range, the base schema's range is used, else the type's default (count ≥ 0, fraction 0–1, year within `defaults.years`). Measure entities may give `range` for result values. Lint checks given values (entities, `about` filters, answers) against ranges.

**Ablations, citations and author claims.**

- *Ablation* is a compare whose `against` is the built-in result field `without` (a `component` of the approach): `about: {approach: AdaptiveCache, measure: p99 latency}`, `answer: {op: compare, against: {without: admission filter}, studies: {improves: 2, no_effect: 0, worsens: 0}, pooled_change: {value: -9, unit: "%"}}` means the full approach is 9% faster than without the filter. Ablation facts no question uses are made as background.
- *Citations* are made by the world step, not by questions: `defaults.citations: {per_paper: [3, 8], disagreeing_share: 0.2}`. A conflict answer may add `cited: true` so that one of the two papers cites the other as disagreeing.
- *Author claims*: every paper gets a conclusion. `overclaiming_papers: n` on a compare or best question makes n of its papers conclude more than their own numbers show (compare: a stronger direction than the paper's own study, e.g. "reduces latency" on a no_effect study; best: "the fastest known" while another paper reports a better result). Lint checks n ≤ the question's papers and that the op supports it. The plan records each claim and whether it overclaims.

New ops are plugins (a Python entry point in the group `paperbuilder.ops`) with the same three parts: documented answer shape, solver, recompute. Questions may share studies and papers; lint reports when two answers cannot both hold.

## Pipeline

```
input ─► 1 lint ─► 2 solve ─► 3 world ─► 4 plan ─► 5 write ─► 6 check ─► 7 verify ─► 8 report + export
         (code)    (code)     (code)     (code)     (LLM)      (code)    (model+code)    (code)
```

1. **Lint.** Validate the input against the user's schema (kinds, fields, entity names, op answer shapes; closest-match suggestions for typos); explain in plain words what is impossible or vague (e.g. "pooled +4.2 is not possible with 1 improving study out of 4 at these sample sizes") and suggest a fix. Nothing runs until lint passes.
2. **Solve (answer → evidence).** Find the facts that make each given answer true: which studies, which results, which numbers. Numbers come from a small constraint search (results, seeds, deltas, pooled value consistent with each other). Pool only results of the same metric and setting. Check by recomputing every answer from the chosen facts.
3. **World.** Names (invented but plausible), aliases and abbreviations, papers with years and venues, a citation graph between the papers, background facts, distractors (true near-miss facts aimed at each question, e.g. the same method on a similar dataset), conflicts where the question needs them.
4. **Plan.** One plan per paper: sections (abstract, introduction, related work, method, experimental setup, results, ablation, limitations, conclusion); for every fact its section, paragraph, form (sentence or table), difficulty level, the question(s) it serves; the author claim and whether it overclaims. Plan validator: every needed fact placed exactly once, distributed facts split across two sections, evidence-level answers stated in no single paper.
5. **Write.** One LLM call per paragraph; tables, numbers and citations are made by code. Planted facts in markers ⟦F12⟧ … ⟦/F12⟧, numbers as placeholders {N-17}, citations as {CITE:P3}. Connecting text is free but may not state facts about world entities. Style targets (sentence length, citations per 100 words) are settings.
6. **Check (code).** Every marker exactly once, no unknown ids, placeholders only inside their own fact, level rules hold. Fill numbers and citations, strip markers, record exact character positions. One repair call per failed paragraph, with only the failed checks; otherwise mark the paper failed.
7. **Verify.** (a) Each marked span states its fact: a verifier model different from the writer, with code gates (subject named, metric and setting fit). (b) Additions: a blind reader (no facts given) reads each paragraph; claims about world entities outside markers are additions. (c) Contradictions: code compares reader claims and author claims with the world and across sections. One repair call per paragraph; record what remains.
8. **Report and export.** Output folder: papers (Markdown, optional PDF), world.json, facts.jsonl (with question ids, level, section, character positions), questions.jsonl (with gold answers and the facts each needs), plans, and report.html with the quality numbers below. Formats documented in docs/format.md. Exporters for other formats (e.g. the thesis benchmark format) are separate plugins.

## Variants

`build variant --change <fact-id>=<new value>`: change one fact, re-solve affected answers, rewrite only the paragraphs holding that fact, and output the pair with the expected answer change (Tim: changing one study's result should change the answer predictably).

## Quality report (every build)

- Fact recall: planned facts with a verified span / planned facts.
- Writer precision: planned / (planned + additions), from the blind reader.
- Realism: distribution check against a stored sample of real CS papers (sentence length, hedging, citations and numbers per 100 words; effect sizes first).
- Shortcut rate: each question asked without papers; should be near guessing.
- Plus repairs, remaining contradictions, model calls, tokens, cost and time per paper. Intervals: exact binomial.

## Models and running

- config.yaml names an OpenAI-compatible endpoint and key per role (writer, verifier, reader). The tool refuses to run if writer and verifier are the same model. Every call is logged with model and cost.
- Before a build: an estimate of calls, tokens and cost. During: progress per paper. Calls are cached by input hash, so a stopped build resumes. Same input + seed + cache = same output.
- No pilot runs are needed: every check runs per paper inside the loop.

## Reuse from paper-factory (copy in, with its tests)

Updated 27 Nov 2026 (decisions with Aditya). Code is copied, never imported, from `services/paper-factory/src/paperfactory` (Aditya's current version on the cluster, not an old clone). `docs/origin.md` in the new repo records the paper-factory commit that contains the committed `plan.py` and `levels.py`, and the thesis-scorer commit for `stats.py`. Thesis-repo paths and settings are removed.

**Rule:** a module is copied in the phase that first uses it, never earlier. Phase 1 copies only modules whose tests pass unchanged (apart from renamed imports and test-data paths). Every later module is copied with its tests rewritten on a small computer-science test-data builder written in the new repo. `materials.py` is not copied.

Phase 1 (copied 27 Nov 2026, 102 of 105 tests pass):

| Source | Use in the new repo |
|---|---|
| quant.py | numbers, intervals, pooling and I² (fix in Phase 2: pool only the same metric, unit and condition) |
| plan.py, levels.py | content plan per paper and difficulty levels (levels needs plan); start of step 4 |
| names.py, text.py | invented names, aliases, name matching, sentence splitting; `numbers_in` (with `canon`, `NUM`) copied into text.py from numspans.py |
| world.py | near-miss rule for distractors, fact rules |
| packs.py + pack format | the field/genre pack format. The old law, medicine, materials and llm packs come along only because the copied tests use them; they move to test data when the CS packs exist |
| topics.py | real topic lists and number ranges; the OpenAlex key file comes from config.yaml (`env_file`), not the thesis repo |
| cost.py | cost per call |
| realism.py | realism measures (quality metric 3). Its "section kinds" count needs the blind reader and numspans; its 3 tests fail until Phase 5 brings those in |
| thesis-scorer stats.py | exact binomial (Clopper–Pearson) intervals |

Later phases:

| Source | Phase | Use in the new repo |
|---|---|---|
| style.py, forms.py | 4 | style and layout cards from real papers; style targets for writing |
| llm.py, files.py, meta.py | 4 | model layer with cache and call log; safe writes; provenance |
| numspans.py (gate + three-field verifier) | 5 | step 7a |
| readback.py (read-back tools and sorting) | 5 | step 7b (blind reader); also fixes realism's "section kinds" tests |
| labels.py | 5 | hand-label export and agreement for the verifier |
| evaluate.py style-leak test | 6 | distractor difficulty check |

Not copied: write.py (PaperOrchestra; replaced by per-paragraph writing), seed.py (RDF/SPARQL gold; answers now come from the input and the solver), materials.py (test data now comes from the CS test-data builder), repair.py and the post-hoc tag step (positions are known by construction), workbench.py and api.py (thesis UI).

## Phases (each ends with tests, a short result, then STOP for "next")

1. **Skeleton, copied modules, input file, lint, README.** Copy the Phase 1 modules in "Reuse" with their tests. Package, CLI (build, lint, estimate, report), the input schema with the example above, lint messages, README quickstart. Phase 1 includes the systems pack as the first ready-made schema and `docs/ops.md` for the eight built-in ops. Accept: lint catches 10 hand-made bad inputs with clear messages.
2. **Solve and world.** compare, lookup and best first. Accept: every answer recomputed from the solved facts equals the given answer; impossible inputs are rejected with a reason.
3. **Plan.** Accept: plan validator tests; evidence-level questions have no single answering paper.
4. **Write and check** with a fake writer in tests and a real model behind the config. Accept: checks catch hand-made bad paragraphs (missing marker, unknown id, number outside its fact, invented citation).
5. **Verify.** Accept: controls (wrong number, right number wrong fact, planted addition, planted contradiction) caught; rates with intervals.
6. **Report, export, variants.** Accept: report.html for a 12-paper build; a variant pair differing in one fact.
7. **All ops, realism sample of real CS papers, scale.** Then measure cost per paper before large builds.

## Open questions (ask Aditya before Phase 2)

- Repo: decided 27 Nov 2026: `paper-builder` (package `paperbuilder`), owner guptaaditya746; local folder `~/thesis/paper-builder`.
- Models: plan (27 Nov 2026), decided finally before Phase 4: Qwen writes, Haiku verifies and is the blind reader; each role is one line in config.yaml.
- Free connecting text (default) or planned content only; also to confirm with Tim.
- Where the real CS papers for the realism sample come from (e.g. arXiv cs.CL/cs.LG, downloaded on the cluster).

## Not in scope

QA systems and their scoring; changing the existing thesis benchmark (it stays frozen with its measured errors); fields other than computer science.
