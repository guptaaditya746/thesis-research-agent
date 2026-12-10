"""Part 5: four questions of collection H05 with their answer key, both answers (verbatim) and the scores by stage.

Sources: public/questions.json, private/gold.json, private/ledger.json (collection H05);
runs/kgbench/heldout_eval/full/N/answers, full/pqa/answers (raw answers), full/scorer_in (what the scorer was given),
full/scores/H05.N.json and H05.pqa.json (scores). Answers and gold texts are printed character for character.
"Where" points to the numbered signs of Part 4 (ctx["where"], filled when Part 4 is laid out).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from reportlab.platypus import KeepTogether, PageBreak, Spacer

from common import LIGHT, WIDTH, P, boxed, esc, grid, mono, portrait_doc
from data import CID, EVAL, PICKED, D

PART = "Part 5: Four questions"
WHY = {
    "Q06": "The only question of this collection on which the two systems get a different verdict.",
    "Q01": "A plain definition question. Neither answer gets a point, although N’s answer is close to the wording of the key.",
    "Q05": "A look-up question with numbers from a table. The two systems answer in very different forms.",
    "Q21": "The cross-paper question: does Paper B report a result of Paper A correctly? It needs both papers.",
}
KIND = {"methodology": "methodology", "conceptual": "concept", "factual": "fact look-up", "citation_fidelity": "citation check"}
SEE = {
    "Q06": "Both systems opened Paper A and were shown all three evidence spans. N’s answer stays close to the wording of the "
           "paper, and the NLI model finds both required points in it. PaperQA2’s answer is {pw} words long against {nw} for N "
           "and carries citation strings. Its sentence that ends “… because the analysis can only be approximated from the "
           "methods text” says nearly what required point AP2 says, yet the NLI model gives that point a probability of "
           "{p2:.2f}. This is the judge problem named in Part 6 (limit 1).",
    "Q01": "Both systems opened Paper A and were shown all three evidence spans. N’s first sentence differs from required point "
           "AP1 in a few words only. The NLI model still gives AP1 a probability of {n1:.2f} for N and {p1:.2f} for PaperQA2, "
           "and it flags a contradiction in N’s answer. No point counts for either system. A reader can compare the texts "
           "above and judge whether that verdict is right.",
    "Q05": "N answered with two table cells (40 and 20) and their cell ids. It did not give the combined 30 % and did not say "
           "what counts as a valid link. PaperQA2’s answer contains 40.0%, 20.0% and 30.0% and a sentence on what a valid "
           "link is. The NLI model finds no required point in either answer (highest probability {nmax:.2f} for N, "
           "{pmax:.2f} for PaperQA2).",
    "Q21": "PaperQA2 replied “I cannot answer.” It had been shown both needed spans ({ptok:,} source tokens). N pointed at "
           "the two cells of Table 3 in Paper A and at the two numbers in Paper B’s sentence, and code found that they agree. "
           "N’s answer is these values, not a sentence that says “yes, accurately”; the NLI model does not find the required "
           "point in it. N read the numbers from the table, not from the sentence the key names (E021 or E042), so its find "
           "recall is {nfind:.2f}.",
}


def locate(text: str, paper: str):
    """Unique whitespace-normalised place of a chunk in a paper (copied from thesis_scorer.kgbench.locate)."""
    if not text or not text.strip():
        return None
    ms = list(re.finditer(r"\s+".join(re.escape(part) for part in text.split()), paper))
    return (ms[0].start(), ms[0].end()) if len(ms) == 1 else None


def covered(span: dict, passages: list[dict]) -> bool:
    """A span counts only when the shown passages cover it fully (copied from thesis_scorer.kgbench.covered)."""
    start, end = span["start"], span["end"]
    for a, b in sorted((p["start"], p["end"]) for p in passages if p["paper"] == span["paper_id"]):
        if a > start:
            break
        if b > start:
            start = b
        if start >= end:
            return True
    return False


def shown(system: str, qid: str) -> list[dict]:
    rec = json.loads((EVAL / f"full/scorer_in/{CID}.{system}/{qid}.json").read_text())
    if "passages" in rec:
        return rec["passages"]
    out = []
    for c in rec.get("contexts") or []:
        if c.get("paper") in D.papers:
            at = locate(c.get("text", ""), D.papers[c["paper"]])
            if at:
                out.append({"paper": c["paper"], "start": at[0], "end": at[1]})
    return out


def where(ctx: dict, eid: str) -> str:
    w = ctx.get("where", {}).get(eid)
    return f"Paper {w[0]}, sign {w[1]}, p. {w[2]}" if w else "see Part 4"


def sets_text(sets: list[list[str]]) -> str:
    """Inner list = all needed, outer list = alternatives; brackets only where both occur."""
    def one(group):
        s = " and ".join(mono(e) for e in group)
        return f"({s})" if len(group) > 1 and len(sets) > 1 else s
    return " <b>or</b> ".join(one(g) for g in sets)


def verbatim(text: str, style: str = "quote") -> list:
    return [P(esc(par).replace("\n", "<br/>"), style) for par in text.split("\n\n") if par.strip()]


def yes(x) -> str:
    return "yes" if x else "no"


def question(qid: str, n: int, ctx: dict) -> list:
    g, q = D.gold[qid], D.questions[qid]
    rn, rp = D.answers["N"][qid], D.answers["pqa"][qid]
    sn, sp = D.scores["N"]["questions"][qid], D.scores["pqa"]["questions"][qid]
    papers = " and ".join(f"Paper {p[-1]}" for p in g["papers_options"][0])
    story = [P(f"Question {n} of 4: {qid}", "h2"),
             P(f"<b>Kind:</b> {KIND.get(g['category'], g['category'])} (category <i>{g['category']}</i>). <b>Papers needed:</b> "
               f"{papers}. <b>Why it is shown:</b> {WHY[qid]}", "small"),
             Spacer(1, 4),
             boxed([P(f"<b>{esc(q)}</b>", "quote")], fill=LIGHT)]

    # --- gold
    story.append(P("The answer key (private; made by the generator, never shown to a system)", "h3"))
    story.append(P("<b>Reference answer.</b> " + esc(g["reference_answer"])
                   + (f" <b>Verdict of the key:</b> {esc(g['verdict'])}." if g.get("verdict") else ""), "small"))
    story.append(Spacer(1, 4))
    rows = [["Item", "What a complete answer must state (verbatim from the key)", "Evidence", "Where it is marked in Part 4"]]
    ev_ids = []
    for it in g["required_propositions"]:
        ids = sorted({e for grp in it["evidence_sets"] for e in grp})
        ev_ids += [e for e in ids if e not in ev_ids]
        rows.append([f"<b>{it['id']}</b><br/>required", esc(it["meaning"]), sets_text(it["evidence_sets"]),
                     "<br/>".join(f"{mono(e)}: {where(ctx, e)}" for e in ids)])
    for i, it in enumerate(g.get("essential_qualifications", []), 1):
        ids = sorted({e for grp in it["evidence_sets"] for e in grp})
        ev_ids += [e for e in ids if e not in ev_ids]
        rows.append([f"<b>EQ{i}</b><br/>qualification", esc(it["text"]), sets_text(it["evidence_sets"]),
                     "<br/>".join(f"{mono(e)}: {where(ctx, e)}" for e in ids)])
    story.append(grid(rows, [50, 228, 82, WIDTH - 360], small=True))
    story.append(P(f"Table 5.{n}a. Required items of {qid} and their evidence. In Part 4 this evidence has a heavy underline.", "cap"))
    extra = []
    if g.get("optional_context"):
        extra.append("<b>Optional context</b> (may be said, is not required): "
                     + " ".join(f"{esc(it['text'])} [{', '.join(sorted({e for grp in it['evidence_sets'] for e in grp}))}]"
                                for it in g["optional_context"]))
    if g.get("unjustified_conclusions"):
        extra.append("<b>An answer must not conclude:</b> " + " ".join(f"({i}) {esc(u)}" for i, u in enumerate(g["unjustified_conclusions"], 1)))
    for e in extra:
        story.append(P(e, "small"))
        story.append(Spacer(1, 3))

    # --- answers
    cost = rn["cost"]["total"]
    cites = []
    for ev in rn.get("evidence") or []:
        pid = str(ev["paper"]).replace(f"{CID}_", "")
        if pid in D.papers:
            cites.append(f"Paper {pid[-1]} {ev['start']}–{ev['end']} “{esc(D.papers[pid][ev['start']:ev['end']])}”")
    story.append(KeepTogether([
        P("Answer of system N (verbatim)", "h3"),
        boxed(verbatim(rn["sentence"])),
        P(f"Status <i>{rn['status']}</i>; {rn['turns']} turn(s), {cost['calls']} model call(s), "
          f"{cost['prompt_tokens'] + cost['completion_tokens']:,} tokens, {rn['seconds']:.0f} s. "
          f"<b>Exact references in the record</b> (paper, first and last character, and the text that stands there): "
          + "; ".join(cites) + ".", "tiny"),
        Spacer(1, 5)]))
    tok = rp.get("tokens") or {}
    ptxt = rp["answer"]
    story.append(P("Answer of PaperQA2 (verbatim)", "h3"))
    story.append(boxed(verbatim(ptxt)))
    story.append(P(f"{len(rp.get('contexts') or [])} retrieved chunks in the record; {tok.get('prompt', 0) + tok.get('completion', 0):,} tokens, "
                   f"{rp['seconds']:.0f} s. Strings such as “(unknownauthorsUnknownyearh05papera chunk 1)” are PaperQA2’s own "
                   "citations: paper a of H05, chunk 1. Asterisks are printed as PaperQA2 wrote them.", "tiny"))
    story.append(Spacer(1, 5))

    # --- scores
    def claims(s):
        cs = s["answer"]["claims"]
        det = ", ".join(f"{it['id']} {max(w['entailment'] for w in c['windows']):.2f}" for it, c in zip(g["required_propositions"], cs, strict=True))
        return f"{sum(c['entailment'] for c in cs)} of {len(cs)}<br/><font size='7.6'>probability: {det}</font>"

    def caveats(s):
        cs = s["answer"]["caveats"]
        if not cs:
            return "none required"
        return f"{sum(c['entailment'] for c in cs)} of {len(cs)}<br/><font size='7.6'>probability: " + ", ".join(
            f"EQ{i} {max(w['entailment'] for w in c['windows']):.2f}" for i, c in enumerate(cs, 1)) + "</font>"

    def spans(system):
        ps = shown(system, qid)
        return ", ".join(f"{e} {yes(covered(D.evidence[e], ps))}" for e in ev_ids)

    rows = [["Stage", "What is measured", "N", "PaperQA2"],
            ["Paper", "Needed paper(s) opened", yes(sn["retrieval"]["paper_pass"]), yes(sp["retrieval"]["paper_pass"])],
            ["Find", "Find recall (share of evidence spans fully shown)", f"{sn['retrieval']['find_recall']:.2f}", f"{sp['retrieval']['find_recall']:.2f}"],
            ["", "Evidence span shown in full?", spans("N"), spans("pqa")],
            ["", "Source tokens shown to the system", f"{sn['source_tokens_shown']:,}", f"{sp['source_tokens_shown']:,}"],
            ["Answer", "Required points entailed (claim coverage)", claims(sn), claims(sp)],
            ["", "Essential qualifications entailed", caveats(sn), caveats(sp)],
            ["", "Contradiction flagged / listed overclaim", f"{yes(sn['answer']['contradiction'])} / {yes(sn['answer']['overclaim'])}",
             f"{yes(sp['answer']['contradiction'])} / {yes(sp['answer']['overclaim'])}"],
            ["", "<b>Rubric complete</b>", f"<b>{yes(sn['answer']['rubric_complete'])}</b>", f"<b>{yes(sp['answer']['rubric_complete'])}</b>"]]
    fmt = dict(
        nw=len(rn["sentence"].split()), pw=len(ptxt.split()),
        n1=max(w["entailment"] for w in sn["answer"]["claims"][0]["windows"]),
        p1=max(w["entailment"] for w in sp["answer"]["claims"][0]["windows"]),
        p2=max(w["entailment"] for w in sp["answer"]["claims"][-1]["windows"]),
        nmax=max(max(w["entailment"] for w in c["windows"]) for c in sn["answer"]["claims"]),
        pmax=max(max(w["entailment"] for w in c["windows"]) for c in sp["answer"]["claims"]),
        ptok=sp["source_tokens_shown"], nfind=sn["retrieval"]["find_recall"])
    story.append(KeepTogether([
        P("Scores by stage (from the scorer output)", "h3"),
        grid(rows, [50, 190, (WIDTH - 240) / 2, (WIDTH - 240) / 2], small=True, shade=[len(rows) - 1]),
        P(f"Table 5.{n}b. Scores of {qid} for both systems. “Probability” is the highest entailment probability the NLI model "
          "gave for that item; an item counts when entailment is the most likely of the three labels.", "cap"),
        boxed([P("<b>What to see.</b> " + SEE[qid].format(**fmt), "small")], bar=False)]))
    return story


def guard() -> list[str]:
    """Every fact stated in the "What to see" boxes, checked against the records. A failed check is reported."""
    bad, count = [], []

    def need(ok: bool, what: str) -> None:
        count.append(what)
        if not ok:
            bad.append("Part 5 text no longer matches the data: " + what)

    def s(system, qid):
        return D.scores[system]["questions"][qid]

    def entailed(system, qid):
        return sum(c["entailment"] for c in s(system, qid)["answer"]["claims"])

    for qid in PICKED:                                   # the scorer's find recall, recomputed from what was shown
        for system in ("N", "pqa"):
            ps = shown(system, qid)
            items = D.gold[qid]["required_propositions"] + D.gold[qid].get("essential_qualifications", [])
            rec = sum(max(sum(covered(D.evidence[e], ps) for e in g) / len(g) for g in it["evidence_sets"]) for it in items) / len(items)
            need(abs(rec - s(system, qid)["retrieval"]["find_recall"]) < 1e-9, f"{qid} {system}: recomputed find recall {rec:.2f}")
    pq = {q: D.answers["pqa"][q]["answer"] for q in PICKED}
    nq = {q: D.answers["N"][q]["sentence"] for q in PICKED}
    need(s("N", "Q06")["answer"]["rubric_complete"] and not s("pqa", "Q06")["answer"]["rubric_complete"], "Q06 verdicts")
    need("because the analysis can only be approximated from the methods text" in pq["Q06"], "Q06 PaperQA2 sentence")
    need(all(s(x, q)["retrieval"]["find_recall"] == 1 for x in ("N", "pqa") for q in ("Q06", "Q01")), "Q06/Q01 find recall 1.00")
    need(s("N", "Q01")["answer"]["contradiction"] and entailed("N", "Q01") == 0 and entailed("pqa", "Q01") == 0, "Q01 verdicts")
    need("30" not in nq["Q05"].replace("n = 30", "") and "link" not in nq["Q05"], "Q05 N answer")
    need(all(x in pq["Q05"] for x in ("40.0%", "20.0%", "30.0%", "A valid link resolves")), "Q05 PaperQA2 answer")
    need(entailed("N", "Q05") == 0 and entailed("pqa", "Q05") == 0, "Q05 verdicts")
    need(pq["Q21"].strip() == "I cannot answer." and s("pqa", "Q21")["retrieval"]["find_recall"] == 1, "Q21 PaperQA2")
    need("all agree" in nq["Q21"] and entailed("N", "Q21") == 0, "Q21 N answer")
    n21 = shown("N", "Q21")
    need(covered(D.evidence["E043"], n21) and not covered(D.evidence["E021"], n21) and not covered(D.evidence["E042"], n21), "Q21 N evidence")
    only = [q for q in D.gold if s("N", q)["answer"]["rubric_complete"] != s("pqa", q)["answer"]["rubric_complete"]]
    need(only == ["Q06"], "Q06 is the only question with different verdicts")
    return bad, len(count)


def build(out: Path, first_page: int, ctx: dict) -> int:
    bad, checked = guard()
    ctx.setdefault("problems", []).extend(x for x in bad if x not in ctx.get("problems", []))
    ctx.setdefault("checks", {})["statements of the Part 5 comment boxes checked against the records"] = checked
    cats = [KIND.get(D.gold[q]["category"], D.gold[q]["category"]) for q in PICKED]
    story = [P("Part 5. Four questions, from key to score", "h1"),
             P("Each question is shown with its private answer key, the answers of both systems word for word, and what the "
               "scorer made of them.", "sub"),
             P(f"The collection has {len(D.gold)} released questions. Four are printed here: {', '.join(PICKED)}. They were picked "
               f"because they are short and general, are of four different kinds ({', '.join(cats)}), and include the one question "
               "on which the two systems get a different verdict (Q06) and one question that needs two papers (Q21). They "
               "are not a random sample and say nothing about average quality; the numbers for all questions are in Part 6."),
             P("How to read a page: the grey box holds the question as both systems received it. Table a lists what the key "
               "requires and where the evidence is marked in the printed papers of Part 4. The two framed boxes hold the "
               "answers, unchanged. Table b gives the scores by stage. The last box says, in plain words, what can be seen."),
             Spacer(1, 4)]
    for n, qid in enumerate(PICKED, 1):
        if n > 1:
            story.append(PageBreak())
        story += question(qid, n, ctx)
    return portrait_doc(out, PART, first_page, story, "Case study H05, part 5: four questions")
