"""Part 3: how the answers are scored (thesis-scorer, "Simplified kgbench scoring").
Drawn from services/thesis-scorer/README.md, src/thesis_scorer/kgbench.py and
runs/kgbench/heldout_eval/scripts (adapt_n.py, adapt_pqa.py, score_gpu.py, score_all.sh, summarize.py).
The example strip uses runs/kgbench/heldout_eval/full/scores/H05.N.json and H05.pqa.json, question Q06.
"""
from pathlib import Path

from data import D
from diagram import Sheet

PART = "Part 3: Architecture of the evaluation"


def build(out: Path, first_page: int, ctx: dict) -> int:
    s = Sheet(out, PART, first_page, "PART 3  ·  FIGURE 3  ·  EVALUATION BY STAGE",
              "Evaluation: Paper, Find, Answer, scored against the private key",
              "Both systems answer the same questions over the same 30 papers. Their records are brought into one form. "
              "The scorer then asks, stage by stage, where an answer was lost.",
              "no Haiku call in scoring||the answer stage uses a small local language model",
              kinds=("code", "nli", "off"), body=11.9)
    R1, H1 = 104, 150
    R2, H2 = 296, 196
    R3, H3 = 530, 104
    W1 = 338
    xs = (36, 392, 748)

    s.box(xs[0], R1, W1, H1, "code", "A  ·  CODE  ·  scripts/adapt_n.py", "Bring an N record into scorer form", body=
          "<b>Answer</b> = N's answer sentence. <b>Papers opened</b> = the papers of everything N read in full or cited.||"
          "<b>Passages shown</b> = character ranges of the paragraphs and tables N was shown in full. They are "
          "<b>rebuilt by code</b> from the ids in the record, not logged as text. Search previews are not counted.")
    s.box(xs[1], R1, W1, H1, "code", "B  ·  CODE  ·  scripts/adapt_pqa.py, kgbench.py locate()", "Bring a PaperQA2 record into scorer form", body=
          "<b>Answer</b> = PaperQA2's answer text, with its citation strings. <b>Passages shown</b> = its retrieved "
          "chunks, about 5,000 characters each.||"
          "The scorer finds the one place where each chunk stands in the paper. All chunks were placed. Chunks from "
          "papers of other collections are dropped.")
    s.box(xs[2], R1, W1, H1, "code", "C  ·  CODE  ·  kgbench.py load_corpus()", "Load and verify the private key", body=
          "Per question: required points and essential qualifications, each with evidence sets (all of an inner "
          "list, any of the outer list).||"
          "Scoring stops if a paper's hash differs from the ledger, or if an evidence quote does not stand exactly "
          "at its recorded characters.")

    sw_ = (238, 262, 196, 318)
    sx = [36]
    for w in sw_[:-1]:
        sx.append(sx[-1] + w + 12)
    s.box(sx[0], R2, sw_[0], H2, "code", "1  ·  CODE  ·  retrieval()", "Paper: were the needed papers opened?", body=
          "<b>Pass</b> when, for every gold item, at least one of its evidence sets lies only in papers the system "
          "opened.||Extra papers that were opened are listed but do not count against the system.")
    s.box(sx[1], R2, sw_[1], H2, "code", "2  ·  CODE  ·  retrieval(), covered()", "Find: was the evidence shown?", body=
          "A gold span counts only when the shown passages cover it <b>fully</b>. Per gold item: the best evidence "
          "set's share of covered spans. <b>Find recall</b> = mean over the items.||"
          "The scorer also counts the <b>source tokens shown</b>. Recall does not use that count: a system that is "
          "shown more text covers more spans.")
    s.box(sx[2], R2, sw_[2], H2, "off", "3  ·  NOT SCORED", "Extract: were the facts pulled out?", body=
          "Would need hand-checked source facts per question, and works only on PaperQA2's chunk summaries.||"
          "N does not log what it extracted. This stage has <b>no score</b> here.")
    s.box(sx[3], R2, sw_[3], H2, "nli", "4  ·  MiniLM NLI  ·  score_answer(), evaluate()", "Answer: does it state the gold points?", body=
          "For each required point and each essential qualification the model "
          "<code>nli-MiniLM2-L6-H768</code> decides: does the answer <b>entail</b> it, contradict it, or neither? A long "
          "answer is cut into windows of 1 to 3 sentences.||"
          "<b>Claim coverage</b> = share of required points entailed. <b>Caveat coverage</b> = the same for "
          "qualifications.||"
          "<b>Rubric complete</b> = every point and qualification entailed, none contradicted, no listed overclaim.")

    s.box(xs[0], R3, W1, H3, "code", "CODE  ·  thesis-scorer compare-kgbench", "Pair the two systems", body=
          "Per question: is the rubric complete for N, and for PaperQA2? Counts wins, ties and losses. N is the reference.")
    s.box(xs[1], R3, W1, H3, "code", "CODE  ·  scripts/summarize.py", "Tables per collection and pooled", body=
          "Paper pass, median find recall, mean coverage, rubric complete, contradictions, tokens and minutes, "
          "written to <code>heldout_eval/summary.md</code>.")
    s.box(xs[2], R3, W1, H3, "off", "NOT RUN YET  ·  thesis-scorer audit-kgbench", "Human audit of the judge", body=
          "Draws 8 paired questions for two independent readers and reports how often the automatic verdict agrees "
          "with them. Until then the answer scores are unverified.")

    bus1 = (R1 + H1 + R2) / 2 - 2
    for x in xs:
        s.arrow([(x + W1 / 2, R1 + H1), (x + W1 / 2, bus1)], head=False)
    s.arrow([(xs[0] + W1 / 2, bus1), (xs[2] + W1 / 2, bus1)], head=False)
    for x, w in zip(sx, sw_, strict=True):
        s.arrow([(x + w / 2, bus1), (x + w / 2, R2)])
    s.lab(561, bus1 + 3, "PER QUESTION: ANSWER  ·  PAPERS OPENED  ·  PASSAGES SHOWN  ·  GOLD ITEMS WITH EVIDENCE SPANS", center=True)
    m2 = R2 + H2 / 2
    for i in range(3):
        s.arrow([(sx[i] + sw_[i], m2), (sx[i + 1], m2)], dashed=(i >= 1), lw=1.0)
    bus2 = (R2 + H2 + R3) / 2
    for x, w in zip(sx, sw_, strict=True):
        s.arrow([(x + w / 2, R2 + H2), (x + w / 2, bus2)], head=False)
    s.arrow([(sx[0] + sw_[0] / 2, bus2), (sx[3] + sw_[3] / 2, bus2)], head=False)
    for x in xs:
        s.arrow([(x + W1 / 2, bus2), (x + W1 / 2, R3)], dashed=(x == xs[2]))
    s.lab(561, bus2 + 3, "ONE REPORT PER COLLECTION AND SYSTEM, WITH EVERY QUESTION AND EVERY NLI PROBABILITY  (scores/H05.N.json)", center=True)

    g = D.gold["Q06"]
    n, p = D.scores["N"]["questions"]["Q06"], D.scores["pqa"]["questions"]["Q06"]
    ev = sorted({e for it in g["required_propositions"] for grp in it["evidence_sets"] for e in grp})

    def probs(q):
        return " and ".join(f"{max(w['entailment'] for w in c['windows']):.2f}" for c in q["answer"]["claims"])

    def cov(q):
        cs = q["answer"]["claims"]
        return f"{sum(c['entailment'] for c in cs)} of {len(cs)}"

    s.strip(R3 + H3 + 12, 54, "EXAMPLE  ·  QUESTION H05_Q06 (PRINTED IN FULL IN PART 5)",
            f"The key has {len(g['required_propositions'])} required points with evidence {', '.join(ev)}, all in Paper A. "
            f"<b>Paper:</b> both systems opened Paper A: pass. <b>Find:</b> N was shown {n['source_tokens_shown']:,} source "
            f"tokens, PaperQA2 {p['source_tokens_shown']:,}; both cover every span: recall "
            f"{n['retrieval']['find_recall']:.2f} and {p['retrieval']['find_recall']:.2f}. <b>Answer:</b> N {cov(n)} points "
            f"entailed (probabilities {probs(n)}): rubric complete. PaperQA2 {cov(p)} (probabilities {probs(p)}): not "
            "complete. Part 6 explains why this last gap may be too large.")
    s.foot(R3 + H3 + 74, [
        ("CODE", "<code>services/thesis-scorer/src/thesis_scorer/kgbench.py</code> (README section “Simplified kgbench scoring”)  ·  "
                 "<code>runs/kgbench/heldout_eval/scripts/</code>  <b>adapt_n.py</b>, <b>adapt_pqa.py</b>, <b>score_gpu.py</b> "
                 "(same model on a GPU), <b>score_all.sh</b>, <b>summarize.py</b>"),
    ], caption="Figure 3. The evaluation. Grey title bar: code. Dark grey title bar: the local NLI model. Dashed frame: "
               "defined but not run or not scored in this evaluation.")
    return s.save()
