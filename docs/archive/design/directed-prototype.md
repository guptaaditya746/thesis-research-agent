# Prototype: agent-directed evidence QA vs a fixed order with one repair (8 Dec 2026)

Opt-in code in `backend/evqa/directed/` (`tools.py`, `prompts.py`, `loop.py`, `__main__.py`); fake-LM tests in
`backend/evqa/tests/test_directed.py` (5 pass). `evqa run` is unchanged and stays the baseline. Nothing committed.

## How to run

```
cd backend
EVQA_LM_CACHE=$PWD/../runs/directed/llm-cache.jsonl \
  uv run python -m evqa.directed --variant both --qids p01 p02 --budget 14 --out ../runs/directed/try
# new questions: --questions-file Q.jsonl ({qid, question} only); replay: --seed p02=../runs/directed/p02-replay-seed.json
```

Both variants share the following:
- the model: Haiku 5.5, through evqa's LM wrapper;
- `MakeChecklist`: subject, measure and conditions, all copied from the question and checked by code;
- the tools: `search` (exact-word grep, no embeddings), `open_context` (the passage with its heading and its
  neighbours; a table keeps its bold caption) and `submit_finding`;
- the checks: code anchor checks first (`tools.check_finding`), then a blind `VerifyFinding` call that sees
  only the source text and the finding;
- the answer, written by code;
- a budget of 14 calls, counted by code.

What differs:
- **fixed**: one search on the checklist's content words, then the top 3 passages are opened, then one
  `ProposeFindings` call, a submit per finding, one repair call that gets the rejection reasons, and the answer.
- **agent**: `NextAction` picks one action per step from the checklist and the evidence record. The record
  holds open requirements, verified, disputed and rejected findings with their reasons, opened references and
  searches.

Runs: `runs/directed/` (fresh cache file, real calls).
- agent: `practice/`, `fresh/`, `p02-replay/`
- fixed: `practice-fixed2/`, `fresh-fixed2/`, `p02-replay-fixed2/`

The first fixed runs (`practice/fixed`, `fresh/fixed`) had a harness bug: the search used whole phrases, which
never match, and the bad output then crashed the variant. They are not counted. Only the checklist call was a
cache hit in the reruns.

Questions:
- Practice p01, p02, p04, p08, p09, p10. These are the lookup, best and abstain types the prototype handles. They
  were already used to develop evqa, so they are not fresh.
- 4 new dev questions in `runs/directed/fresh-questions.jsonl`. Their gold is in `fresh-gold.json`, taken from
  fact ids and used only for this judging, never by the code.
- p03, p05, p06 and p07 (effect, trend, list, conflict) are out of scope: the prototype has only lookup and best.

## The three checks (observed)

1. **Easy lookup, p01** ("What rank did team Marlow Lab reach ...").
   - Agent: searched, opened P19, submitted "Marlow-run1: 5 [P19:38]". It was verified and the agent stopped.
     8 calls.
   - Fixed: its single word search did not bring the rank passage into the top 3, so it answered "not found"
     (wrong). 3 calls.
2. **Tessera p02 replay.** The recorded candidate ("novice participants", quote "| Tessera (group novice) |
   67.3 ± 9.1 |") was submitted first, for both variants.
   - Code check: value verified, condition c1 rejected with "value is not copied from the quote".
   - Agent: "c1 was rejected because its quote was not copied ... reopening P17:24 to copy the exact row label"
     -> resubmitted "group novice" -> verified -> stopped. 6 calls.
   - Fixed: the repair call got the same reason and wrote "group novice" -> verified. 6 calls.
   - Both answer 67.3 [P17:24]. Live p02 without the replay is also right in both, as is the new expert-group
     question f1 (72.0). Note: the evqa pipeline gets p02 wrong (the same rejection, with no repair).
3. **Missing phase.**
   - **p09** (final phase of Marlow Lab's best run). The agent searched for "marlow-bestrun-1" and found P20,
     which the evqa pipeline never finds. It read that P20's row is "phase pilot", searched for a final-phase
     row, and stopped: "c1 (final phase) is not stated for any Marlow run; the only Marlow row, marlow-bestrun-1
     at 0.549 (P20:26), is labelled pilot phase". But it never submitted the value, so the code answer only says
     "No verified value was found". The specific uncertainty sits in the trace, not in the answer. Fixed also
     abstained.
   - **f4** ("What nDCG@10 did BM25 reach in the final phase of ArgSift 2026?"). The agent saw BM25 0.352 in P19
     and searched 5 times for a phase. It stopped without submitting: same gap, the answer says "not found"
     instead of "0.352 found, phase not established". **Fixed answered "ArgSift organiser baseline: 0.355
     [P20:26]": an unsupported claim.** The finding's own subject was the baseline, the verifier checked it
     against that subject, and code never compares a finding's subject with the checklist's subject.

## Side by side (10 questions)

| | agent | fixed + 1 repair | evqa pipeline (practice only, caption run) |
|---|---|---|---|
| Fully supported correct (incl. right abstentions) | **8** (p01 p02 p08 p09 p10 f1 f2 f4) | 6 (p02 p08 p09 p10 f1 f3) | 5 of 6 practice (p02 wrong) |
| Winner right, but rivals never verified | 2 (p04, f3) | 1 (p04) | - |
| False "not found" | 0 | 2 (p01, f2) | 1 (p02) |
| Unsupported claims | 2 "Best: X" with rivals not established (p04, f3) | 2: f4 wrong subject, p04 "Best" | - |
| Calls (sum) | 108 | 35 | 456 requests for all 10 practice questions |
| Prompt / output tokens | 661k / 49k | 158k / 15k | not comparable |
| Seconds (sum, 3 questions at a time) | 464 | 126 | - |

Judged by me against gold, not by thesis-scorer. With 10 questions the difference (8 vs 6) is not significant.
f4 counts as a right abstention for the agent, although it does not name the open phase.

## What triggered the agent's decisions

- A rejection reason led straight to a reread and a corrected quote (p02 replay).
- A run name seen in a search snippet ("marlow-bestrun-1") led to the paper evqa misses (p09).
- An open condition led to 2-5 more searches for it (p09, f4), and then to a stop with a specific reason.
- Cost: on unanswerable questions the agent spends the whole budget searching (p10, f4: 14 calls each).

## Problems seen in both variants (code, not orchestration)

1. A finding's subject is not checked against the checklist subject (fixed f4).
2. "Best: X" is printed when rivals are not established. It should say "only X established".
3. A value found without its condition is not recorded unless the agent submits it, so the answer loses "found,
   condition open" (agent p09, f4).

## Recommendation

Keep the fixed workflow with repair as the default, but test a bounded agent-directed **search** step for open
requirements. The agent's wins (p01, f2, p09's P20) all came from choosing better search terms after reading
snippets, not from reordering read/verify. The repair alone fixed the Tessera case for both. The agent cost
about 3 times the calls, 4 times the tokens and 3.7 times the time.

Before any next comparison, fix the 3 code problems above, which affect both variants. Then rerun both on new
questions only, with comparisons and lists added (not built yet), since 6 of these 10 were already used.
