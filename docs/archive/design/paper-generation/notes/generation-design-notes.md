# Paper generation: design notes (Fable helper, 7 Dec 2026; not built)

## Pipeline
1 questions (human) -> input.yaml
2 lint + freeze missing answers (code) -> questions_gold.json
3 pick Webis cluster; layouts, table shapes, word shares, reference lists (code + human check) -> seed/forms.json, seed/references.bib
4 world: invented methods, real datasets/measures, ~20 papers, citation graph, results making answers true, near-miss + background facts (code) -> world.json, facts.jsonl
5 plan per paper: layout from 2-3 random Webis donors; each fact -> section, paragraph, table cell, level, question id (code) -> plans/<paper>.json
6 render PaperOrchestra inputs (code) -> idea.md, experimental_log.md, template, guidelines.md
7 write: outline, intro/related work, sections (Haiku) -> marked draft
8 gate: markers once, fill numbers/citations, record positions (code + 1 repair) -> paper, facts_positions.jsonl
9 verify: span verifier, blind reader, contradiction check -> checks.json
10 report + export (code)

## Where PaperOrchestra fights determinism
- Outline agent picks sections/tables -> feed it the code plan as the outline, or skip.
- Section writer writes many sections per call -> per-paragraph fact list, markers required.
- Refinement may move/soften/drop facts -> run on marked text; revert if any marker moves or is lost.
- Literature agent searches Semantic Scholar -> turn off; closed list of citation keys.

## Open questions (helper's pick)
1 Gold first; "latest RAG system" as a second independent check, disagreements reviewed by hand.
2 Keep outline (pass-through), section writer, 1 refinement; stub lit search.
3 Shared world across papers (needed for conflict/trend/best).
4 "Realistic questions": templates from questions real Webis papers answer; human approves all 40.
5 Output: 6-page PDF via real template; positions kept in source.

## Risks
Templated papers; gold never checked independently; 20 papers / 40 q = wide error bars; Haiku writes and judges; implausible numbers.

## Measures (95% intervals)
Fact recall; unplanned additions; contradictions; answerability (human/stronger model vs gold); closed-book shortcut ~0; realism vs 100 Webis papers + small blind human real/fake test. Verifier/reader from a different model than the writer; hand-audit ~50 facts.
