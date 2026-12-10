# System N redesign: index-free, protocol-guided, traceable (design, 10 Dec 2026)

Status (10 Dec 2026): implemented in `backend/evqa/research/`; checked against the code. Section 1 observed facts
(about the old N). 2 Architecture: implemented (`structure.py` kept). 3 Documents: implemented. 4 Tools: implemented.
5 Ledger: implemented. 6 Answer contract: implemented (E-ids and numbers checked; the rest is the model's job).
7 Protocol: partly (draft, LLM, human terminal, sim-junior, freeze and hash done; amendments not yet).
8 Engine: implemented. 9 Eval record: partly (`cost_usd` is null; a changed document gives `tool_error`, not a flag).
10 Evaluation plan: partly (pilot runs exist; scorer versioning and new questions are other work). 11 Open: still open.

## 1. Audit (observed facts)

| Part | Where | What it does now |
|---|---|---|
| Agent loop | `backend/evqa/research/agent.py` (`investigate`, prompt `investigate-v6`) | JSON reply per turn (`{"note","calls"}`), up to 4 calls/turn, 8 turns default (50 in eval) |
| Search | `research/index.py` | **BM25 index** built over all objects at start; `find` exact text; `titled` |
| Reading | `research/structure.py` (`read_paper`) | parses Markdown into sections, paragraphs, tables (pipe/HTML, broken rows), figures; every object has `start`/`end` char offsets; `check()` verifies them |
| Tools | `research/tools.py` | search, find, outline, read, raw; text results, `kit.seen` = ids shown in full |
| Computing | `research/execute.py` | value/difference/extreme/filter/count/list/trend over cell refs, many checks |
| Model calls | `evqa/compiler/calls.py` `Meter` | Haiku via `evqa.lm`; JSON parse with retries; token counts per step; `ask=` takes a fake model (tests) |
| Start context | `agent.start_context` | code runs BM25 on the question and shows top tables/paragraphs before turn 1 |
| Eval adapter | `experiments/kgbench-eval/adapt_n.py` | rebuilds `passages` from `seen` + evidence refs afterwards (not logged at run time) |
| Scorer | `services/thesis-scorer/.../kgbench.py` | reads `qid, answer, passages{paper,start,end}, papers_opened` (or PaperQA2 `contexts`); NLI judge (MiniLM cross-encoder), no LLM judge |
| Benchmark | `runs/kgbench/heldout_H01..H10` | 30 papers (3 per collection), 181 questions; `private/gold.json` + `ledger.json` (half-open char offsets into the raw UTF-8 file, sha256 per paper) |
| Old results | `runs/kgbench/heldout_eval/full/` | N vs PaperQA2 on all 181 |

Risks found:
1. Search is a pre-built BM25 index, and code (not the model) picks the start context: both break "index-free".
2. Exposure is reconstructed after the run from object ids, not logged when text is shown.
3. The answer is one sentence; no claim-to-evidence map; citations are not scored at all (scorer uses shown passages only).
4. Scorer: NLI misses paraphrases (claim coverage N 0.26, PaperQA2 0.03, `docs/prism-kgbench-problem.md`); a pair over 512 tokens aborts the whole run; no scorer-version field.
5. The `execute` prompt is built for number-table questions; kgbench questions are mostly claims, qualifications, verdicts.

Decisions taken with Aditya (10 Dec): rewrite `evqa/research` in place (old N stays in git `8d30b50cd` and its results on disk);
use H01–H10 as a **pilot** for testing, debugging and improvement (numbers are development-set numbers); a new benchmark is built later for the final evaluation; add new general
questions over the 30 papers; terminal for the researcher mode; small paid practice runs only.

## 2. Target architecture

```
question ──► [protocol stage]  (optional; NO corpus tools exist in this stage)
               autonomous: none │ llm: Haiku drafts+freezes │ human: Haiku drafts, researcher edits, approves
                         │ frozen protocol (json, versioned, hashed)
                         ▼
             [shared engine]  same loop, same tools, same prompt module for all three configs
               tools: list_documents, outline, search, read, calculate, submit_answer
               every source text shown ─► exposure ledger (E-ids, doc hash, lines, chars)
                         ▼
             answer (LLM: text, status, verdict, claims→E-ids, unresolved)  +  runtime metadata
                         ▼
             eval record v1 (system-neutral)  ─► thesis-scorer (unchanged contract: passages, papers_opened, answer)
```

Modules (all under `backend/evqa/research/`, replacing the current files):

| Module | Job |
|---|---|
| `corpus.py` | load a folder of documents read-only; id, path, sha256, line-start table; lazy `structure.read_paper` for outline/tables; re-hash check before each read |
| `search.py` | ripgrep (literal/regex) + RapidFuzz (fuzzy) over the files on demand; no stored index |
| `ledger.py` | exposure ledger: one E-id per distinct span shown; calculation records D-ids |
| `tools.py` | the six tools; every result is bounded text + ledger entries |
| `protocol.py` | protocol schema, drafting, human dialogue, freezing, amendments |
| `engine.py` | the loop, budgets, stopping, termination reason |
| `prompts.py` | system prompt + exploration skill (one module, versioned) |
| `record.py` | eval record v1 and the scorer view |
| `__main__.py` | CLI for all modes |
| `structure.py` | kept as is (reliable parser, already checked against its own offsets) |
| `execute.py`, `index.py` | removed (BM25 and the cell-ref compute language are not part of the new design) |

## 3. Documents, lines, offsets

- **Corpus root**: a folder; the loader takes `*/paper.md` (later: other formats via a converter) and nothing else. For the benchmark: `lib/public/data/dataset/heldout`.
- **Document id**: the folder name (e.g. `H03_PaperA`), kept in records only. The model sees only aliases `D1..Dn` in sorted id order: full ids would reveal the collection grouping and break the no-paper-ids rule (AGENTS.md).
- **Text**: the file decoded as UTF-8, no newline or Unicode normalization (same as the gold ledger). `\r\n` files are refused at load (none exist) rather than silently changed.
- **Lines**: 1-based, split on `\n`; line *k* is chars `[line_start[k], line_start[k+1])`.
- **Chars**: 0-based, half-open, Python string indices (= the gold ledger's convention). ripgrep reports byte offsets; we only take its line numbers and recompute chars in Python, so bytes never leak.
- **Version**: sha256 of the bytes, taken at load; the text is held in memory for the run, so every tool works on that exact version. At the end the files are hashed again; a change marks the record `document_changed`.
- **Last line** ends at `len(text)` (no trailing `\n` needed).

## 4. Tools (what the model sees)

All results are plain text with ids; each source span shown gets an E-id. Limits are settings.

1. `list_documents(filter?, offset=0, limit=50)` → alias, id, title (first `#` line), lines, chars. A title is document text, so it is logged (not as evidence).
2. `outline(doc)` → headings, tables, reference section with line ranges (from `structure.py`).
3. `search(queries[], mode=literal|regex|fuzzy, docs?, case=false, result=documents|snippets, context=0, offset=0, limit=30)`
   - literal/regex: `rg --json --no-ignore --hidden` over the loader's explicit file list (repo `.gitignore` ignores `runs/`), argument list (no shell), `--regex-size-limit`, timeout. Only rg's line numbers are used; text and chars come from the in-memory copy.
   - fuzzy: RapidFuzz `fuzz.partial_ratio` of query vs each line (normalized lowercase), threshold 85 (setting); score shown as "lexical similarity", never as relevance.
   - `documents`: counts per document per query (no source text → no exposure).
   - `snippets`: matching lines (+ `context` lines), a long line clipped to a window around the match. **Order**: round-robin over documents in alias order, within a document by line (no score-based ranking). So the first document cannot fill the page. A truncated page says `showing 1-30 of 112; next offset=30`.
4. `read(doc, start_line, end_line?, expand=none|paragraph|table|section)` → original lines with line numbers; `expand=table` widens to the whole table incl. caption and notes (from `structure.py`); max lines per read (setting) with "cut" notice.
5. `calculate(expression, inputs={name: {value, evidence: E-id}})` → code checks each `value` appears literally in its E-id's text (the model cannot type a new number); then safe arithmetic (AST whitelist: + - * / ** abs min max round, comparisons, percent helpers); result gets a D-id with inputs, evidence and expression. Not a source.
6. `submit_answer({...})` → validated (§6); rejected with a message if invalid, so the model can fix it.

Excluded on purpose: shell, Python, file paths outside the corpus root, any gold or `private/` path (the corpus root is
the library's `public/data` copy; the loader refuses a root containing `private`, `gold`, `ledger`).

## 5. Exposure ledger

- An E-id is created when text is **shown**, for **exactly the characters sent to the model** (after any clipping), computed in Python. Same doc+range shown again → same E-id. Field `via: search|read` lets recall be reported split (old N counted only full reads).
- Entry: `{evidence_id, document_id, alias, document_hash, start_line, end_line, start_char, end_char, text, via: search|read, call_no}`.
- `documents` results and match counts create no E-id (no passage exposure), but are logged in the action trace.
- The model may cite only E-ids from the ledger; unknown ids reject the submission.

## 6. Answer contract (written by the model)

```json
{"answer": "...", "status": "answered|partial|abstained", "verdict": "supported|contradicted|insufficient_evidence|null",
 "claims": [{"claim_id": "C1", "text": "...", "type": "reported|derived|inferred", "evidence_ids": ["E3"], "derivation_id": null}],
 "unresolved": ["..."], "protocol_status": {"SQ1": "addressed|unresolved|not_answerable"}}
```

Code checks: every E-id/D-id exists; every number in a reported claim appears in its cited text; reported claims cite ≥1 E-id; derived claims cite a D-id; every sentence of
`answer` that has a number or a named finding is covered by a claim (number check is exact by code: each number in
`answer` must appear in a claim; the rest is the model's job and is not claimed as verified). Semantic truth is not
checked here (that is the scorer's job).

## 7. Protocol

Schema `protocol-v1` (small; only `objective` and `subquestions` required):
`protocol_id, version, original_question, objective, subquestions[{id, question, required}], evidence_requirements[{id,
description, subquestions}], comparison_criteria[], scope{include[], exclude[], limitations[]}, allowed_inferences[],
researcher_hypotheses[], uncertainty_handling, completion_criteria[], authoring: llm|human, status: draft|approved,
approved_at, sha256, changes_vs_question[]`.

- **Isolation by construction**: the protocol stage is a different function that receives no corpus object and has no
  tools; the engine's tool table is only built from a `FrozenProtocol` (or `None` in autonomous mode). A test asserts
  the protocol stage cannot reach the corpus (no corpus arg; patched file open fails if called).
- **Human mode (terminal)**: Haiku drafts protocol + at most 3 clarification questions → researcher answers / edits in
  free text (or `accept`, or `autonomous`) → Haiku folds in the edits once → shown → `approve`. Logged: rounds, seconds,
  edits, both versions, and a "question meaning changed?" flag the researcher sets.
- **LLM mode**: same draft call, no questions, auto-approve; marked `authoring: llm`.
- **Frozen**: dataclass frozen + sha256; the engine re-hashes before submit. Amendments go to a separate list with a reason (human mode asks; LLM/autonomous never amend in v1).
- **Researcher leak risk**: Aditya has seen the H01–H10 gold. Settled 10 Dec: H01–H10 is only a pilot (testing, debugging, improvement); the final evaluation uses a new benchmark he builds, whose gold the protocol author has not seen.
- Hypotheses are listed as "to test", never as findings; the prompt says contrary evidence must be reported.
- `changes_vs_question`: drafter lists any added requirement or narrowed scope; non-empty → record marks those
  items "needs supplementary evaluation"; scoring still uses the original question's gold.

## 8. Engine, budget, stopping

- One loop for all modes. Turn = one Haiku call returning `{"note", "calls"}` (same JSON style as now; keeps `Meter`,
  cache, logging, fake-model tests). Native tool-use API not used (the gateway path is text in / text out).
- Budgets (settings): max LLM calls, max tool calls, max total tokens, max source chars shown, max seconds. A reserve
  (1 call + N tokens) is kept for the answer: when only the reserve is left, the model gets "answer now", tools off.
- Loop guard: identical tool call repeated → not run, message instead.
- Termination reason (separate from answer status and verdict): `completed | budget_exhausted | search_exhausted |
  cancelled | tool_error | failed`.
- Before submit, the prompt asks for a short completeness check (question parts, protocol items); code checks the
  structure only.

## 9. Eval record v1 (system-neutral)

```
schema: "eval-record-v1", qid, system_id, run_id, corpus_version (sha of sorted doc hashes), model,
answer, status, verdict, cited_documents[], cited_passages[{document_id, start, end}],
exposed_passages[{document_id, start, end}], resource{llm_calls, tool_calls, input_tokens, output_tokens,
source_chars_shown, seconds, cost_usd|null}, termination,
ext: {claims, protocol{id, version, authoring, coverage, changes_vs_question}, calculations, trace}
```
`null` = not available; `[]` = available and empty. The scorer view stays the existing one: `passages` =
exposed passages, `papers_opened` = documents with exposure, `answer` = answer text; mapping to gold paper ids
(`PaperA`) is done by the existing `map.json` in the adapter (one adapter per system, no system logic in the scorer).
Main metrics from v1: **cited** evidence covers gold (what the answer rests on) next to **exposed** evidence covers gold (what the model saw); exposure is never called use. The adapter drops empty spans, merges neighbours and keeps only the scored collection's papers (the scorer raises on `start == end` and on foreign papers).

PaperQA2 in v1: `experiments/kgbench-eval/pqa_record.py` maps each chunk PaperQA2 read to exact offsets (scorer rule:
unique match, whitespace may differ; all 1939 chunks of the 181 answers map). `cited_passages` is null: PaperQA2 cites
"paper chunk N" but saves no chunk number with its contexts. `claims` null. Cost at the same Haiku list price.

## 10. Evaluation plan

Configs: (1) old N (git `8d30b50cd`, existing results), (2) autonomous, (3) LLM protocol, (4) human protocol on a
small subset (~10 questions), (5) PaperQA2 (existing results). Same corpus, questions, Haiku, scorer, budgets.
Protocol cost reported separately and in the total.
Scorer work (separate, versioned): add `scorer_version`; make judge failures "unscorable" instead of aborting; tests
for paraphrase, numbers, negation, contradiction, missing qualification, Unicode offsets, OR evidence sets. Gold is not changed.
New general questions over the 30 papers: separate task, after the system works (needs its own gold pipeline).

## 11. Open points (to settle)

- **Index-free, defined**: no retrieval structure is built before the question is known; no learned or score-based ranking; per-run parse of a document's outline happens only when a tool asks for it. Fuzzy scores are shown but do not reorder results.
- Fuzzy threshold and unit (line vs sentence): start with line, threshold 85, measure.
- Whether the model sees aliases `D1` or full ids: start with aliases (shorter, fewer copy errors).
- New general questions: within one collection only, or across all 30 papers (then the 3-paper gold ledgers must be joined)?

## 12. How to run

Library (papers and question texts only; no gold): `LIB=runs/kgbench/eval/<run>/lib`, built by
`python experiments/kgbench-eval/build_library.py $LIB --collections heldout_H05`.
Model calls cost money: start with one question.

```
cd backend
R=../runs/kgbench/eval/mytest; D=$LIB/public/data/dataset/heldout

# 1. autonomous, one question
uv run --no-sync python -m evqa.research ask --docs $D --question "..." --qid q1 --out $R/answers

# 2. human protocol in the terminal (saves $R/answers/q1.protocol.json; reuse with --protocol-file)
uv run --no-sync python -m evqa.research ask --docs $D --question "..." --mode human --out $R/answers
# after the run: the answer with every claim and its exact source text, then 4 feedback questions
# (usefulness 1-5, scope right, sources support claims, free note) -> $R/answers/<qid>.feedback.json;
# saved after each reply; if the terminal drops, finish later: python -m evqa.research feedback --out $R/answers --qid <qid>
# the protocol and the dialogue log (rounds, edits, seconds, meaning changed) -> <qid>.protocol.json and <qid>.json

# 3. llm-protocol batch (questions file: one {"qid","question"} per line; --qids H05_Q01,H05_Q02 picks some)
bash ../experiments/kgbench-eval/run_n.sh $LIB $R 10 llm-protocol      # args: LIB OUT PARALLEL MODE

# 4. sim-junior batch
uv run --no-sync python -m evqa.research batch --docs $D --questions-file $LIB/public/questions.jsonl \
   --mode sim-junior --parallel 10 --out $R/answers
```

`run_n.sh` with MODE `autonomous` (default) is the autonomous batch. Each question writes `<qid>.json` (raw run) and
`<qid>.record.json` (eval-record-v1). A finished question is skipped; `--force` runs it again.

Adapt and score on the GPU (scorer env; `<job>` is the Slurm job with a GPU):

```
cd backend && uv run --no-sync python ../experiments/kgbench-eval/adapt_n.py $LIB $R/answers H05 $R/scorer_in/H05.N
cd ../services/thesis-scorer
HF_HUB_OFFLINE=1 srun --jobid=<job> --overlap --mem=0 --cpu-bind=none -n1 -c8 uv run --no-sync python \
   ../../experiments/kgbench-eval/score_many.py ../../runs/kgbench $R/scorer_in $R/scores
```

Add `--cited` to `adapt_n.py` (folder `H05.Ncited`) to score only the cited spans. Folder names are
`<collection>.<variant>`; score files are `<collection>.<variant>.json`; existing scores are kept unless `--force`.
Compare (standard library only):

```
python experiments/kgbench-eval/compare_subset.py new=$R/scores:N old=runs/kgbench/eval/<other>/scores:N
```

## 13. Known limitations

- Exposure is not use: the model may be shown a passage and not rely on it. Compare cited and exposed recall.
- Aliases D1.. follow sorted document ids, so a collection's papers sit next to each other and hint at the grouping.
- `cost_usd` is an estimate at the Haiku list price (cache hits count as 0); there is no dollar budget.
- `experiments/research-eval/controlled.py` and `run_set.sh` (old agent) were removed; `arch_system.py` in the
  case study still draws the old N on purpose (history, as evaluated).
- Gold is group-local (3 papers) but search is corpus-wide, so a correct passage in another collection looks wrong.
  Being fixed in a separate benchmark-validation effort.
- Pilot numbers are development-set numbers on 20 questions; they are not a final result.
- Protocol amendments are not implemented; the model's claim-to-evidence map is checked for ids and numbers only.
- NLI scoring misses paraphrases (`docs/prism-kgbench-problem.md`); scorer work is separate.
