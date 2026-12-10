# Note for the scorer work: the NLI judge penalises careful answers (10 Dec 2026)

**Judge:** `cross-encoder/nli-MiniLM2-L6-H768` in `services/thesis-scorer/src/thesis_scorer/kgbench.py` (`MiniLM`,
`score_answer`). The premise is the whole answer, split into windows. A gold point counts as contradicted if any
window's top label is "contradiction".

**Evidence:** one question, two answers with the same content. Files are in `runs/kgbench/eval/`.
- Question H06_Q01: "How do the direct and mediated routes by which a finding enters a general reference article
  differ in the source cited and in timing?"
- Gold has 2 points: (1) direct cites the original paper, mediated cites a later review or textbook; (2) direct is
  within twelve months, mediated is unrestricted in time.
- Autonomous answer (`pilot_n2_auto_v3`, 3 sentences, same content): both points entailed (0.70, 0.92).
- Protocol answer (`pilot_n2_llm-protocol`): the same 3 sentences plus "The one dated direct example entered at
  eight weeks, and the mediated example gives no date. The documents do not report lag separately for each route."
  Both points are judged CONTRADICTED (0.43, 0.50). Coverage drops from 1.0 to 0.0.

**Effect on the pilot (20 questions):** claim coverage is 0.34 for autonomous, 0.21 with an LLM-written protocol
and 0.17 with a simulated junior researcher. Protocol answers are longer and state more limits, and the judge
punishes exactly that. Earlier checks on 7 "contradiction" cases found 6 judge errors. The judge flagged
near-verbatim paraphrases and omissions as contradictions.

**Request:** the judge cannot compare answer styles fairly. Options:
- per-claim judging against the matching sentence only;
- treating "not reported" or limit sentences as neutral;
- an LLM judge with a fixed rubric, validated on a small hand-labelled set.

Any of these needs a scorer version bump, and old results must be rescored.
