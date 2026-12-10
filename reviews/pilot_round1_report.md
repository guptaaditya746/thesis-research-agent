# Pilot round 1 (kgbench v2): outcomes, confirmed problems, smallest coherent fix

9 Dec 2026. Both pilots ran on the v2 code with Haiku only. No code or artifacts were changed after the user's instruction of 9 Dec. Artifacts:
- `runs/kgbench/pilot_a_legal/`, with logs `pilot_a_legal.run1.log`, `.run2.log` and `.log`;
- `runs/kgbench/pilot_b_taxonomy/`, with logs `.run1.log` and `.log`.

Every failed run has a manifest, `failure_details.json`, `study_repair/` and `attempts/`.

## 1. Outcomes

| | Pilot A (legal, experimental idea) | Pilot B (taxonomy, conceptual idea) |
|---|---|---|
| Plan | conceptual taxonomy → benchmark experiment → length-matched ablation; links applies, critiques | conceptual analysis → annotation study → conceptual and qualitative case study; links compares, critiques, synthesises |
| Study | passed on the first try, with 0 blocking issues and 0 repairs | passed after 1 accepted repair (issue `wrong_relation:K14,K28` resolved, not reintroduced) |
| Study content | 32 propositions; 3 designs; **0 measurements, 0 Results**; all 4 attributions accurate | 32 propositions; 3 designs; 4 measurements; 3 Results; Definitions and Distinctions |
| Papers | 3 written (1 id-leak repair) | 3 written (4 failed attempts repaired) |
| Ledger | **failed** in all 3 runs: (1) invented quote, (2) 7 "material" elaborations, (3) one malformed support item for PaperC:K25 | **failed** in 2 runs: (1) 9 "material" elaborations, (2) one remaining self-contradiction in PaperB |
| Questions, gold, validation | never reached | never reached |
| Calls, tokens (in / out / thinking) | 41 calls; 438k / 219k / 129k; 592 s | 49 calls; 590k / 277k / 161k; 712 s |
| Ledger share of tokens | 293k in / 119k out (67% / 54%) | 333k in / 133k out (56% / 48%) |

Token counts include calls replayed from the cache, at their original cost.

**What worked.** The original failure mechanism is gone: the study stage passed in both pilots, and the issue ledger behaved as designed. The two plans really differ in method and in paper relationships, so the shape is no longer forced. Pilot B even chose an annotation study with measured agreement.

**What did not.** No collection finished, so nothing can yet be said about question quality or gold.

## 2. Which of the user's architectural problems the artifacts confirm

| Problem (user, 9 Dec) | Confirmed? | Evidence |
|---|---|---|
| Generation is free, but verification treats every unplanned statement as a defect | **Yes** | Run 1 of both pilots: elaborations rated "material" (reasons for a rule, how annotators recorded difficulty). After my conflict/addition split, pilot B still rated design implications and normative conclusions as "addition" (6 items) and routed them to repair. |
| Per-stage relaxing is a workaround pattern | **Yes, by me** | The SOFT quote rule and the conflict/addition split each patched one verifier and did not change the policy |
| No paper-level contract: a promised contribution can be absent | **Yes** | In pilot A the plan says "the two later papers need retrieval measurements". The study gives PaperB (a "controlled retrieval benchmark") and PaperC (an "ablation experiment") 0 measurements and 0 Results; their questions and hypotheses stay `open`. Validation passed. |
| Haiku-written exact quotes are fragile | **Yes** | Pilot A run 1: an invented quote was repeated through 3 repairs, and the stage died. Verify attempts with non-verbatim quotes occur in both pilots. |
| Failure scope is too wide | **Yes** | Pilot A run 3: one support item had the wrong number of sets, and the whole collection failed, with three papers already written and 24 of 32 occurrences otherwise processable |
| Repair is not local | **Yes** | Paper repair rewrites the whole paper. In pilot B, PaperC repair rounds left 13 then 10 problems, and PaperB's round 2 was reverted. Each round re-runs verify, support and unplanned checks on the whole paper, which is why the ledger costs the most. |
| Intentional disagreements recognised | Not testable yet | No study had a non-accurate attribution, since nothing asked for one. Pilot B's PaperC critiques PaperA, and its claims were handled as normal attributions. |

### Why pilot A has no measured results (root cause)

- **Plan:** correct. Its approach states "the two later papers need retrieval measurements".
- **Knowledge generator: the cause.** `prompts/generate_knowledge.md` rule 2 says: "Nothing here is required: no hypotheses, no experiments, no numbers…". That was my over-correction against forced shapes. Nothing tells Haiku that a paper whose method measures something must report what it measured.
- **Reviewer: missed it.** Its kinds only cover things that are present and wrong (conflicts, mismatches), not a promised contribution that is absent. `plan_conflict` reads as "contradicts", and absence is not contradiction.
- **Python: no rule.** Nothing ties a paper's method to the kind of knowledge it must contain.
- **Repair:** never triggered, since there was no issue.

### One finding the strict checker got right

Pilot B's PaperB says both "all three taxonomies were applied to the same query set" and "the alternatives were applied in place of the reference taxonomy". That is a real self-contradiction and should block. It survived because whole-paper repair was busy with 7 other routed "problems", most of them elaborations. Local repair aimed at this one paragraph would very likely have fixed it.

## 3. Smallest coherent change: one content policy, used by every stage

The idea: **the study controls material scientific commitments; everything else is free.** Every generator, checker and repair uses the same three categories, the same per-paper contract and the same failure scopes. Each stage then checks its stated contract and adds no rules of its own.

### 3.1 One content policy (shared text, included in the write, classify and review prompts)

1. **Controlled knowledge** (the study decides it). A claim is controlled if it is any of:
   - a finding, result, observation or measured value of this paper;
   - a definition, distinction or category scheme the paper proposes;
   - a hypothesis, method choice, limitation or contribution;
   - a conclusion;
   - any claim about what a cited paper said or found.
2. **Permitted elaboration** (free). Reasons, illustrations, worked examples, methodological clarifications, arguments for a controlled claim, and implications or recommendations explicitly framed as such. None of these may assert a new controlled claim.
3. **Free narrative.** Framing, transitions, structure, prose.

The claim checker (renamed from `find_unplanned` to `classify_claims`) gives each flagged passage one label:
- `elaboration`, which needs no action;
- `new_commitment`, a new controlled claim not in the study, such as an invented finding, number or attribution, or a conclusion wider than the paper's own evidence;
- `contradiction`, which conflicts with the study or with the paper itself.

There is no "minor" bucket to argue over.

### 3.2 Paper contract (derived, not planned separately)

- **Planner.** It adds one field per paper: `evidence` = `measured | qualitative | conceptual | review`. Haiku chooses it from the idea, so nothing forces a shape. A paper's method text and its evidence kind must agree.
- **Python.** It derives each paper's contract from that field and the study:
  - **measured:** at least one design with measurements, and at least one `established` Result or Observation tied to that design that a measurement supports;
  - **qualitative:** at least one Observation and at least one Interpretation tied to a design; no measurement required;
  - **conceptual:** at least one Definition, Distinction or Contribution with status `proposed`; no design required;
  - **review:** at least one AttributedClaim per cited paper and at least one synthesis Interpretation.

  The contract also lists the paper's own controlled propositions as "must be published" (the existing occurrences).
- **Enforcement.** The contract is a Python rule in `validate_study` (issue kind `contract`), so it is repairable by ops like any other issue. The knowledge prompt loses rule 2's "nothing is required" wording and states the contract instead. The reviewer gets one more kind, `contribution_absent`, meaning the paper's role or contribution promises something its knowledge doesn't contain; it is blocking.

### 3.3 Passage selection instead of quotes

- **`papers.passages(md)`.** It splits a paper into stable ids P001… for sentences, plus one id per table row, with offsets. Python builds this list.
- **Verification.** `verify_paper`, `check_support` and `classify_claims` receive the numbered passages and return passage ids only. Python builds evidence (quote = `doc[start:end]`), offsets and hashes.
- **Effect.**
  - An invented quote becomes impossible.
  - An unknown id invalidates only that annotation.
  - Several passages can jointly support a claim, and alternative passage sets are allowed.
  - Output also gets shorter, since ids replace quote text.
- **Leaks.** The SOFT rule is removed. Passage ids are private and never appear in public files.

### 3.4 Per-item failure in every Haiku check

- **Items.** `llm.ask_json` gets an `items=` mode: the check returns failures per item, the repair loop retries only while attempts remain, and after the last attempt invalid items are dropped and recorded instead of failing the call. Only an invalid envelope fails a call.
- **Scope.** Annotations, support judgements, claim labels, gold entries and question comparisons all use it. The PaperC:K25 case then leaves one occurrence unverified and the run continues.

### 3.5 Local paper repair

- **What it repairs.** Repair targets passages: the contradiction or new-commitment passages, plus the missing occurrences with the paragraph where they belong.
- **How.**
  - Haiku gets those paragraphs, the brief items involved and the policy.
  - It returns replacement paragraphs, and Python splices them into the paper.
  - Only occurrences and claims whose passages changed are re-verified.
- **Limits.** At most 2 rounds. A version is accepted only if the routed problems decrease, as in the study loop. This bounds the ledger's cost and stops whole-paper churn.

### 3.6 Failure boundaries (one table in CONTRACT.md)

| Scope | Fails the collection | Fails only the item |
|---|---|---|
| Study | blocking Python, review or contract issue left after repair and fallback | minor review issues (recorded) |
| Paper | a `contradiction` left after repair; a contract item of the paper not published | a non-core occurrence not verified (recorded, never gold) |
| Claims | — | a `new_commitment` left after repair: its passages are marked uncontrolled, excluded from gold, and any question whose gold touches them is rejected |
| Annotation item | — | invalid ids or shape: that annotation is dropped |
| Question or gold | fewer than a minimum usable count (proposed: 8 kept) | unsupported gold, blind disagreement (review queue), duplicate |

### 3.7 Stage contracts

CONTRACT.md gets one table row per stage, with the columns:
- inputs and outputs;
- deterministic rules and semantic rules;
- blocking criteria and permitted variation;
- repair boundary and rejection behaviour.

Each reviewer and checker prompt is generated against its own row, with no extra requirements.

### 3.8 Regression tests (all mocked, before any new pilot)

Built from the pilot artifacts where possible:
- **Elaboration survives:** pilot B's "reasons for the overlap rule" passage.
- **Invented finding detected:** an addition like "the effect was largest in X" is labelled `new_commitment`, even though it agrees with the plan.
- **Contradiction blocks:** pilot B's PaperB self-contradiction is labelled `contradiction`, and local repair is attempted.
- **Disagreement recognised:** an intentional overstated attribution fixture.
- **Promised measurements enforced:** pilot A's study fails the `measured` contract for PaperB and PaperC.
- **Conceptual passes:** the conceptual fixture passes with no numbers.
- **Qualitative passes:** a qualitative fixture passes with no measurement records.
- **No invented quotes:** passage selection cannot produce a quote absent from the source, and an unknown id drops only that annotation.
- **Item failure stays local:** the PaperC:K25 shape replayed from pilot A's attempts leaves one occurrence unverified, and the run continues.
- **Unsupported gold:** excluded individually, with the reason recorded.

### Cost

No new model calls are added. `find_unplanned` becomes `classify_claims` (same count). Passage ids shorten outputs, and local repair with partial re-verification removes most of the ledger's repeated whole-paper checks, which were 56–67% of input tokens.

## 4. Not changed

- Haiku only.
- No new agents.
- One new plan field (`evidence`) and one review kind; no ontology growth.
- The study repair loop, issue ledger, briefs, cache and failure manifests stay as they are.
