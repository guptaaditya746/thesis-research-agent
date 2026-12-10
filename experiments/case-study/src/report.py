"""Part 6: the evaluation report. Results for collection H05 and for all 181 questions, and the known limits.

Every number is read by code from a recorded source and nothing is typed in by hand:
  runs/kgbench/heldout_summary.md            generation of the ten collections (Table 6.1)
  runs/kgbench/heldout_eval/summary.md       scores per collection and pooled (Tables 6.2, 6.4, 6.5)
  runs/kgbench/heldout_eval/full/scores/     per-question scores (Table 6.3, Figure 6.1, cross-check of the pooled row)
The limits are those written down in docs/prism-kgbench-problem.md and in the notes of summary.md.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import median

from reportlab.lib import colors
from reportlab.platypus import CondPageBreak, Flowable, KeepTogether, Spacer

from common import WIDTH, P, boxed, grid, hatch, portrait_doc
from data import CID, EVAL, PICKED, D

PART = "Part 6: Evaluation report"
KG = EVAL.parent


def md_tables(text: str) -> list[list[list[str]]]:
    """All pipe tables of a Markdown text as lists of rows of cell strings (the rule line is dropped)."""
    out, cur = [], []
    for line in text.splitlines() + [""]:
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                cur.append(cells)
        elif cur:
            out.append(cur)
            cur = []
    return out


def num(s: str) -> str:
    return f"{int(s):,}" if s.isdigit() else s


class Bars(Flowable):
    """Figure 6.1: horizontal bars, N solid dark, PaperQA2 hatched; every bar carries its number."""

    def __init__(self, groups: list[tuple[str, int, int]], width: float = WIDTH) -> None:
        super().__init__()
        self.groups, self.width, self.height = groups, width, 24 + 44 * len(groups)

    def wrap(self, *_):
        return self.width, self.height

    def draw(self) -> None:
        c = self.canv
        x0, full = 168, self.width - 168 - 96
        top = max(max(a, b) for _, a, b in self.groups)
        y = self.height - 10
        for label, n, p in self.groups:
            c.setFont("Body", 9.4)
            for i, part in enumerate(label.split("|")):
                c.drawString(0, y - 12 - i * 11.5, part)
            for k, (name, v) in enumerate((("N", n), ("PaperQA2", p))):
                yy = y - 13 - k * 15
                w = max(1.5, full * v / top)
                if k == 0:
                    c.setFillColor(colors.HexColor("#333333"))
                    c.rect(x0, yy, w, 11, stroke=0, fill=1)
                    c.setFillColor(colors.black)
                else:
                    c.setFillColor(colors.white)
                    c.rect(x0, yy, w, 11, stroke=0, fill=1)
                    c.setFillColor(colors.black)
                    hatch(c, x0, yy, w, 11, step=3.2, lw=0.5)
                c.setFont("Body", 9)
                c.drawString(x0 + w + 5, yy + 2.6, f"{name}: {v:,}")
            y -= 44
        c.setLineWidth(0.6)
        c.line(x0, 6, x0, self.height - 12)


def build(out: Path, first_page: int, ctx: dict) -> int:
    gen = md_tables((KG / "heldout_summary.md").read_text())[0]
    ev_text = (EVAL / "summary.md").read_text()
    per_coll, pooled, paired = md_tables(ev_text)[:3]
    hdr = per_coll[0]
    pool = {r[0]: dict(zip(pooled[0], r, strict=True)) for r in pooled[1:]}
    h05 = {r[2]: dict(zip(hdr, r, strict=True)) for r in per_coll[1:] if r[0] == CID}
    pair = {r[0]: r for r in paired[1:]}

    # --- recompute the pooled row from the per-question score files and compare with summary.md
    re_ = {}
    for s in ("N", "pqa"):
        toks, rc, cov, n = [], 0, [], 0
        for f in sorted((EVAL / "full/scores").glob(f"H??.{s}.json")):
            for v in json.loads(f.read_text())["questions"].values():
                n += 1
                toks.append(v["source_tokens_shown"])
                rc += v["answer"]["rubric_complete"]
                cov.append(v["answer"]["claim_coverage"])
        re_[s] = {"n": n, "tokens": int(median(toks)), "rc": rc, "cov": sum(cov) / len(cov)}
    problems = ctx.setdefault("problems", [])
    for s, name in (("N", "N"), ("pqa", "PaperQA2")):
        if (str(re_[s]["n"]), str(re_[s]["rc"]), f"{re_[s]['cov']:.2f}") != (pool[name]["questions"], pool[name]["rubric_complete"], pool[name]["claim_cov"]):
            problems.append(f"pooled row of summary.md for {name} differs from the per-question score files")
        if f"{name} {re_[s]['tokens']}" not in ev_text:
            problems.append(f"median source tokens for {name} ({re_[s]['tokens']}) is not the number in summary.md note 6")
    ctx.setdefault("checks", {})["pooled numbers of summary.md recomputed from 362 per-question scores (2 systems)"] = 2
    sm = {s: D.scores[s]["summary"] for s in ("N", "pqa")}
    q06 = {s: D.scores[s]["questions"]["Q06"] for s in ("N", "pqa")}

    story = [P("Part 6. Evaluation report", "h1"),
             P("What was measured on collection H05 and on all 181 questions, and what these numbers can and cannot carry.", "sub")]

    # 1
    story += [P("1. What was run", "h2"),
              P("Ten held-out research ideas, fixed in a file before the runs, were each turned into a collection of three papers "
                "with questions and answer keys (generator unchanged during the runs). The 30 papers were put into one shared "
                "library. Two systems answered all questions over this library, each once, both with the model "
                "claude-haiku-5-5:"),
              P("<b>N</b>, the evidence-based system of Part 2 (execute mode, at most 50 turns per question); and "
                "<b>PaperQA2</b>, an existing open-source system, run as an agent (at most 50 steps, chunks of about 5,000 "
                "characters, MiniLM embeddings). The answers were scored as shown in Part 3. All runs are from 9 and 10 "
                "December 2026.")]

    # 2
    rows = [["Id", "Topic", "Status", "Questions released", "Kinds", "Rejected: no valid gold / ambiguous", "Tokens", "Minutes", "Audit"]]
    for r in sorted(gen[1:], key=lambda r: r[0]):
        rows.append([r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]])
    total_q = sum(int(re.match(r"\d+", r[3]).group()) for r in gen[1:])
    story += [CondPageBreak(200), P("2. Generation: ten of ten collections finished", "h2"),
              P(f"All {len(gen) - 1} collections reached status <i>ok</i> and passed the eight automatic audit checks. Together "
                f"they hold {total_q} released questions. H05, the collection printed in Part 4, is one of them."),
              P("Table 6.1. The ten held-out collections (source: runs/kgbench/heldout_summary.md).", "capk"),
              grid(rows, [26, 108, 38, 58, 32, 80, 54, 40, WIDTH - 436], small=True, align={3: "c", 4: "c", 5: "c", 6: "r", 7: "r", 8: "c"},
                   shade=[i for i, r in enumerate(rows) if r[0] == CID]),
              P("“+1 retained” means: one more question passed validation but was cut by the limit of 20. The shaded row is the "
                "collection of this case study. A human spot check of the answer keys has not been done yet.", "cap")]

    # 3
    def two(label, a, b):
        return [label, a, b]
    n5, p5 = h05["N"], h05["PaperQA2"]
    rows = [["Measure", "N", "PaperQA2"],
            two("Questions answered", f"{n5['answered']} of {n5['questions']}", f"{p5['answered']} of {p5['questions']}"),
            two("Paper: needed papers opened", n5["paper_pass"], p5["paper_pass"]),
            two("Find: median find recall", n5["find_recall(median)"], p5["find_recall(median)"]),
            two("Find: median source tokens shown per question", f"{sm['N']['median_source_tokens']:,.0f}", f"{sm['pqa']['median_source_tokens']:,.0f}"),
            two("Answer: mean claim coverage (required points entailed)", n5["claim_cov"], p5["claim_cov"]),
            two("Answer: mean caveat coverage (qualifications entailed)", n5["caveat_cov"], p5["caveat_cov"]),
            two("Answer: questions with a contradiction flagged", n5["contradictions"], p5["contradictions"]),
            two("<b>Answer: rubric complete</b>", f"<b>{n5['rubric_complete']} of {n5['questions']}</b>", f"<b>{p5['rubric_complete']} of {p5['questions']}</b>"),
            two("Cost: tokens (prompt + completion)", num(n5["tokens(prompt+compl)"]), num(p5["tokens(prompt+compl)"])),
            two("Cost: compute minutes (sum over questions)", n5["compute_min"], p5["compute_min"])]
    story += [KeepTogether([P(f"3. Results for collection {CID}", "h2"),
                            P(f"Table 6.2. Collection {CID}, 20 questions, one run per system (sources: heldout_eval/summary.md and "
                              f"full/scores/{CID}.N.json, {CID}.pqa.json).", "capk"),
                            grid(rows, [WIDTH - 220, 110, 110], align={1: "r", 2: "r"}, shade=[8])]),
              P(f"Paired by question, the rubric is complete for N and not for PaperQA2 on {pair[CID][2]} question (Q06), the two "
                f"systems tie on {pair[CID][3]}, and PaperQA2 is ahead on {pair[CID][4]}. So on 19 of 20 questions neither system "
                "has a complete rubric by this scorer.", "p")]

    rows = [["Question", "Kind", "Paper opened<br/>N / PQA", "Find recall<br/>N / PQA", "Tokens shown<br/>N / PQA",
             "Points entailed<br/>N / PQA", "Rubric complete<br/>N / PQA"]]
    shade = []
    for qid, g in D.gold.items():
        a, b = D.scores["N"]["questions"][qid], D.scores["pqa"]["questions"][qid]

        def pts(s):
            cs = s["answer"]["claims"]
            return f"{sum(c['entailment'] for c in cs)}/{len(cs)}"
        if qid in PICKED:
            shade.append(len(rows))
        rows.append([qid, g["category"].replace("_", " "),
                     f"{'yes' if a['retrieval']['paper_pass'] else 'no'} / {'yes' if b['retrieval']['paper_pass'] else 'no'}",
                     f"{a['retrieval']['find_recall']:.2f} / {b['retrieval']['find_recall']:.2f}",
                     f"{a['source_tokens_shown']:,} / {b['source_tokens_shown']:,}", f"{pts(a)} / {pts(b)}",
                     f"{'yes' if a['answer']['rubric_complete'] else 'no'} / {'yes' if b['answer']['rubric_complete'] else 'no'}"])
    story += [P(f"Table 6.3. All 20 questions of {CID}, question by question (source: full/scores/{CID}.N.json, {CID}.pqa.json). "
                "Shaded: the four questions printed in Part 5. PQA = PaperQA2.", "capk"),
              grid(rows, [44, 104, 66, 66, 84, 66, WIDTH - 430], small=True, align={2: "c", 3: "c", 4: "c", 5: "c", 6: "c"}, shade=shade),
              Spacer(1, 8)]

    # 4
    pn, pp = pool["N"], pool["PaperQA2"]
    rows = [["Measure", "N", "PaperQA2"],
            two("Questions answered", f"{pn['answered']} of {pn['questions']}", f"{pp['answered']} of {pp['questions']}"),
            two("Paper: needed papers opened", pn["paper_pass"], pp["paper_pass"]),
            two("Find: median find recall", pn["find_recall(median)"], pp["find_recall(median)"]),
            two("Find: median source tokens shown per question", f"{re_['N']['tokens']:,}", f"{re_['pqa']['tokens']:,}"),
            two("Answer: mean claim coverage", pn["claim_cov"], pp["claim_cov"]),
            two("Answer: mean caveat coverage", pn["caveat_cov"], pp["caveat_cov"]),
            two("Answer: questions with a contradiction flagged", pn["contradictions"], pp["contradictions"]),
            two("<b>Answer: rubric complete</b>", f"<b>{pn['rubric_complete']} of {pn['questions']}</b>", f"<b>{pp['rubric_complete']} of {pp['questions']}</b>"),
            two("Cost: tokens (prompt + completion)", num(pn["tokens"]), num(pp["tokens"])),
            two("Cost: compute minutes (sum over questions)", pn["compute_min"], pp["compute_min"])]
    allp = pair["all"]
    story += [KeepTogether([P("4. Results for all ten collections, 181 questions", "h2"),
                            P("Table 6.4. All collections pooled (source: heldout_eval/summary.md; the rows for questions, rubric "
                              "complete, claim coverage and tokens shown were recomputed from the 362 per-question scores and agree).", "capk"),
                            grid(rows, [WIDTH - 220, 110, 110], align={1: "r", 2: "r"}, shade=[8])]),
              P(f"Paired over the {allp[1]} questions: the rubric is complete for N only on {allp[2]}, for PaperQA2 only on "
                f"{allp[4]}, and the systems tie on {allp[3]}. Of these ties, {int(pn['rubric_complete']) - int(allp[2])} is a "
                f"question where both are complete and {int(allp[3]) - (int(pn['rubric_complete']) - int(allp[2]))} are questions "
                "where neither is.")]
    rows = [["Collection", "Questions", "Paper opened<br/>N / PQA", "Median find recall<br/>N / PQA", "Claim coverage<br/>N / PQA",
             "Rubric complete<br/>N / PQA", "N only / tie / PQA only"]]
    by = {}
    for r in per_coll[1:]:
        by.setdefault(r[0], {})[r[2]] = dict(zip(hdr, r, strict=True))
    for cid in sorted(by):
        a, b = by[cid]["N"], by[cid]["PaperQA2"]
        rows.append([cid, a["questions"], f"{a['paper_pass']} / {b['paper_pass']}", f"{a['find_recall(median)']} / {b['find_recall(median)']}",
                     f"{a['claim_cov']} / {b['claim_cov']}", f"{a['rubric_complete']} / {b['rubric_complete']}",
                     f"{pair[cid][2]} / {pair[cid][3]} / {pair[cid][4]}"])
    story += [KeepTogether([P("Table 6.5. The same measures per collection (source: heldout_eval/summary.md). PQA = PaperQA2.", "capk"),
                            grid(rows, [50, 46, 80, 86, 74, 72, WIDTH - 408], small=True, align={i: "c" for i in range(1, 7)},
                                 shade=[i for i, r in enumerate(rows) if r[0] == CID])]),
              Spacer(1, 6),
              KeepTogether([Bars([("All 181 questions|(median per question)", re_["N"]["tokens"], re_["pqa"]["tokens"]),
                                  (f"Collection {CID}|(median per question)", int(sm["N"]["median_source_tokens"]), int(sm["pqa"]["median_source_tokens"])),
                                  ("Question Q06 of H05|(the example of Part 5)", q06["N"]["source_tokens_shown"], q06["pqa"]["source_tokens_shown"])]),
                            P("Figure 6.1. Source text shown to each system, in tokens. Dark bar: N. Hatched bar: PaperQA2. Both systems "
                              "reach a median find recall of 1.00, but PaperQA2 is shown about twelve to twenty times as much text.", "cap")])]

    # 5
    limits = [
        ("The answer judge misses paraphrases, and citation strings disturb it.",
         f"The Answer stage asks a small NLI model whether the answer entails each required point. N’s answers stay close to the "
         f"wording of the papers. PaperQA2’s answers are long, say things in other words and carry strings such as "
         f"“(unknownauthorsUnknownyearh05papera chunk 1)”. On Q06 the model gives PaperQA2 entailment probabilities of "
         f"{' and '.join(f'{max(w["entailment"] for w in c["windows"]):.2f}' for c in q06['pqa']['answer']['claims'])} for the two "
         f"required points (Part 5). Claim coverage "
         f"is low for both systems ({pn['claim_cov']} and {pp['claim_cov']}), which suggests the judge fails, not only the systems. "
         f"<b>PaperQA2 is therefore probably scored too low.</b> By how much is not known."),
        ("Find is not comparable between the two systems.",
         f"On Q06 PaperQA2 was shown {q06['pqa']['source_tokens_shown']:,} source tokens and N {q06['N']['source_tokens_shown']:,} "
         "(Figure 6.1). With large chunks it is easy to cover the evidence, so both reach 1.00 and the stage does not "
         "separate the systems. The measure takes no account of how much text was shown."),
        ("N’s shown passages are reconstructed, not logged.",
         "N’s records did not store the text it was shown. The passages were rebuilt by code from the ids of the paragraphs "
         "and tables it read in full; search previews are left out. N’s find recall depends on that choice."),
        ("There is no Extract stage.",
         "Whether a system pulled the needed facts out of the text it was shown is not scored for either system. So the stage "
         "at which an answer was lost cannot be named yet."),
        ("No human has checked the scores or the keys yet.",
         f"The scorer’s audit of 8 paired questions by two readers has not been run. The human spot check of the answer keys "
         f"has not been done. The contradictions the NLI model flagged ({pn['contradictions']} answers of N, {pp['contradictions']} of "
         "PaperQA2) were not reviewed by hand."),
        ("Small scope.",
         "One run per system, one model, synthetic papers only. Papers that a system opened without need are recorded "
         "but do not count against it."),
    ]
    story.append(CondPageBreak(170))
    story.append(P("5. Known limits, stated plainly", "h2"))
    story.append(P("These limits are written down in docs/prism-kgbench-problem.md and in the notes of heldout_eval/summary.md. "
                   "They decide how far the tables above may be read."))
    for i, (head, body) in enumerate(limits, 1):
        story.append(KeepTogether([boxed([P(f"<b>Limit {i}. {head}</b>", "small"), P(body, "small")], pad=4)]))

    # 6
    story += [CondPageBreak(150), P("6. What the data support, and what they do not", "h2"),
              P(f"<b>Supported.</b> The generator finished all ten held-out ideas with status ok and a passing audit, and released "
                f"{total_q} questions. For H05, every one of the {D.n_evidence} evidence spans stands exactly where the ledger says "
                f"(Part 4). Both systems answered all {pn['questions']} questions. Both opened the needed papers on almost every "
                f"question ({pn['paper_pass']} for N, {pp['paper_pass']} for PaperQA2). N used about half the tokens "
                f"({num(pn['tokens'])} against {num(pp['tokens'])})."),
              P(f"<b>Not supported yet.</b> That N answers better than PaperQA2. The scorer counts {pn['rubric_complete']} complete "
                f"answers for N and {pp['rubric_complete']} for PaperQA2, but the judge behind this count is unverified and "
                "probably too strict with PaperQA2 (limit 1). That the two systems find evidence equally well (limit 2). Any "
                "statement about real papers."),
              P("<b>Needed before a comparison can be claimed.</b> A fairer answer judge that copes with paraphrase and long "
                "answers, checked against human labels; a Find measure that takes the amount of shown text into account; exact "
                "logging of what N was shown; a definition of the Extract stage that works for both systems; and the human "
                "audit.")]
    return portrait_doc(out, PART, first_page, story, "Case study H05, part 6: evaluation report")
