# Fact kinds and question set (draft, 7 Dec 2026)

Merged from a two-agent debate (A: small and exactly checkable; B: realistic coverage). Debate files:
scratchpad `debate/A-round1.md`, `A-round2.md`, `B-round1.md`, `B-round2.md` (not kept in the repo).
Status: waiting for Aditya's OK.

## Questions first, then facts (decided 7 Dec)

Facts are built to fit each question, not the other way round. For each question a planning agent (in the style of
PaperOrchestra's planning step) proposes the facts it needs and look-alike traps, as structured JSON. Code checks
them (schema, ranges, one value per setting, rules such as kept = recruited − excluded) and then derives the gold.
Gold stays code-made.

## What each question varies on (7 axes, agreed 7 Dec)

1. Question type (lookup, effect, best, trend, list, conflict, absent, near_miss, out_of_scope).
2. Difficulty D1–D4.
3. Answerable or not reported.
4. One paper or several.
5. Paper type: new method, test collection, empirical comparison, user study, shared-task notebook.
6. How many facts the answer needs (one value, or several combined).
7. Traps nearby (same method on another dataset, an old value quoted from an earlier paper).

## Building blocks grow on demand, then freeze (decided 7 Dec)

Names, ranges, table shapes and references start small. When a question needs something new (e.g. a made-up
dataset "HarborQA" with an nDCG@10 range), the planning agent adds it, code checks it (new name, sensible range),
and it is saved to the pack files. After that it is fixed; with the same seed a rebuild gives the same papers.
Form cards (decided 7 Dec): new method and test collection use the 30 and 13 real cards; Sonnet makes 3 cards for each
new type (9 in all), checked by code against the real ones.

Planning agent model: Sonnet (decided 7 Dec). It proposes facts only; code checks them and derives gold.

## Practice vs locked

Practice (10): free to use while building: tune the system, fix prompts, test scoring. Locked (30): run once at
the end, so the score stays honest.

## Fact kinds: result facts plus two new kinds

- **Result fact (R\*)** serves all five paper types; only the meaning of the keys shifts.
  - Empirical comparison: `about` = existing system; `setting.tuning` = default | tuned.
  - User study: `about` = condition; `dataset` = task; measures from a closed list (task time, success rate, SUS,
    Likert mean).
  - Shared-task notebook: `about` = run id; `setting.phase`; organiser baseline rows carry `origin: "task"`.
  - `role: "prior"` marks a value quoted from an earlier made-up paper. It is a trap only, never gold.
- **`count`** (replaces the collection fact) has `kind: collection | study | campaign` and an optional `of`; shares
  are computed from it, never drawn.
  - study: recruited, excluded, kept, groups (through `setting`), platform, design (within | between),
    scale_points. Rules: kept = recruited − excluded; groups sum to kept.
  - campaign: teams, runs_submitted, topics, and a computed `rank`. The world holds a hidden leaderboard of all
    teams, so the rank follows from the values. Both notebooks sit on one task and state the same baseline.
- **`test`** is `{between: [R_a, R_b], test, significant, p?}`. `significant` is computed by rule. A p-value
  appears only for t-tests, where code can compute it from the mean, spread and n.
- Rejected: free-text facts (themes, "why"), drawn p-values or effect sizes, a confidence interval on every
  result, and separate kinds for failures, groups or parameters (these are fields of the kinds above).

## The 40 questions (no new question types)

| Type | Locked | Practice | Locked, multi-paper |
|---|---|---|---|
| lookup (3 locked on count facts) | 7 | 2 | 0 |
| effect (2 use a test fact) | 4 | 1 | 1 |
| best (1 uses rank) | 3 | 1 | 2 |
| trend | 2 | 1 | 1 |
| list | 2 | 1 | 2 |
| conflict (gold adds `differs_in` when a setting explains it) | 4 | 1 | 4 |
| absent / near_miss / out_of_scope | 3 / 4 / 1 | 1 / 1 / 1 | – |
| **Total** | **30** | **10** | **10 of 22** |

- Locked answerable 22, not reported 8 (27%). The "always not reported" baseline therefore scores 27%.
- Paper type (locked): method 12, collection 6, comparison 4, user study 4, notebook 4; at most 3 locked
  questions per paper.
- Difficulty (22 answerable locked): D1 6, D2 5, D3 6, D4 5. A multi-fact question takes its hardest fact's level.
- Practice and locked share no gold fact. Practice covers every type and level.
- Questions are asked as "Which setting differs?", not "Why?", so the answer is one name.

## Scoring rules

- Effect answers keep nuance (decided 7 Dec): gold holds direction (higher/lower/equal, delta) and significance
  (true/false, or none when no test). Each part scores half; with no test, direction scores in full. "Slightly higher
  but not significant" gets full marks.

- Main score is exact match (number, verdict, entity, set, abstain flag); a multi-paper answer counts only if all
  needed papers are cited. The Haiku judge is a side column.
- Answer, citation and refusal are scored apart; report right-among-answered next to right-among-all.
- Each question runs 3 times; the majority answer is scored.
- 95% Wilson intervals only on: overall, answerable vs not reported, single vs multi-paper, D1+D2 vs D3+D4. Single
  levels, single types and single paper types are reported as counts with no claims.
- System vs each baseline: paired sign test on the same 30 locked questions.

## Settled between the two agents

- A pushed: few kinds, exact gold, no judge in the main score, statistics fitting 30 questions.
- B pushed: field names taken from real Webis papers (Zelch 2024, Grimjack 2022, Kiesel 2021), more multi-paper
  questions, design-fact lookups, more weight on the new paper types.
- Split the difference on abstain share (A 9, B 7, merged 8) and multi-paper share (A 9, B 12, merged 10).
