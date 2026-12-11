"""Gold fix file v3: the author's decisions on the 29 questions flagged by validation v1 (review sheet), written as
fixes. Quotes are located in the papers by code (exact, unique); 'old' values are read from the current gold, so a
fix can only apply to the gold it was written for. Run once; it refuses to run on a file that already has v3.

usage (repo .venv):  python review_fixes.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "services/thesis-scorer/src")]
from thesis_scorer import kgbench  # noqa: E402

FIXES = REPO / "runs/kgbench/validation/gold_fixes.json"
WHO = {"decided_by": "Aditya (thesis author, responsible for gold)", "consulted": "advisor", "date": "2026-12-11",
       "found_by": "validation v1 review sheet", "status": "accepted"}
RULE = "Revise only where the question explicitly asks for the content, or the gold is out of date."

gold, evidence, papers, _ = kgbench.load_global(REPO / "runs/kgbench", fixes=FIXES)
G = {q["question_id"]: q for q in gold}


def span(paper: str, quote: str, after: str | None = None) -> dict:
    """Exact, unique location of `quote`; with `after`, unique within the text after that anchor (until the
    next blank-line-separated caption), for rows repeated in several tables."""
    text, base = papers[paper], 0
    if after:
        base = text.index(after)
        end = text.find("**Table", base + len(after))
        text = text[base:end if end > 0 else len(text)]
    got = kgbench.locate(quote, text)
    if got is None:
        raise SystemExit(f"quote not found exactly once in {paper}: {quote[:80]}")
    s, e = base + got[0], base + got[1]
    return {"paper": paper, "start": s, "end": e, "quote": papers[paper][s:e]}


def ref(qid: str, new: str, reason: str) -> dict:
    return {"op": "set_field", "question_id": qid, "field": "reference_answer", "old": G[qid]["reference_answer"],
            "new": new, "reason": reason}


def field(qid: str, name: str, new, reason: str) -> dict:
    return {"op": "set_field", "question_id": qid, "field": name, "old": G[qid].get(name), "new": new, "reason": reason}


def point(qid: str, lst: str, pt: dict, sets: list[list[dict]], reason: str) -> dict:
    return {"op": "add_point", "question_id": qid, "list": lst, "point": pt, "evidence_sets": sets, "reason": reason}


def gold_ev(eid: str) -> dict:
    return {"gold_evidence": eid}


def main() -> None:
    spec = json.loads(FIXES.read_text())
    if spec["version"] != "2":
        raise SystemExit(f"expected fix file version 2, found {spec['version']}")
    A, B, C = "PaperA", "PaperB", "PaperC"
    fx = []

    # H01_Q23: asks whether the cap could have affected recall
    q = "H01_Q23"
    fx.append(point(q, "essential_qualifications",
                    {"text": "The reported recall rests on one cap of four vectors per document, one encoder and one corpus, so recall under other cluster counts is not established."},
                    [[span(f"H01_{C}", "The result is limited to one cap, one encoder and one corpus, and the procurement example shows that individual topics can be lost when clusters merge.")],
                     [span(f"H01_{C}", "The cluster cap, the single encoder and the single corpus mean the result may not carry to other cluster counts, models or collections.")]],
                    "Question asks whether the cap choice could have affected recall; the paper names the single cap as a limit."))
    fx.append(ref(q, G[q]["reference_answer"] + " The result rests on that one cap, one encoder and one corpus, so recall under other cluster counts is not established.",
                  "States the added qualification."))

    # H02_Q06: asks what rival accounts have been offered; the think-aloud study offers one
    q = "H02_Q06"
    fx.append(point(q, "required_propositions",
                    {"id": "AP4", "meaning": "A later think-aloud study found that source credibility and currency mismatch made up about a quarter of coded disagreements, a part that a topicality-only account does not cover."},
                    [[span(f"H02_{C}", "But the share of source credibility and currency mismatch, about a quarter of coded cases in both sets, is a substantial part of disagreement that a topicality-only account does not cover.")]],
                    "Question asks what rival accounts have been offered; the think-aloud study (H02 PaperC) offers one."))
    fx.append(ref(q, G[q]["reference_answer"] + " A later think-aloud study offers a further account: source credibility and currency mismatch made up about a quarter of coded disagreements, which a topicality-only account does not cover.",
                  "States the added point."))
    fx.append(field(q, "min_papers", 2, "The added point comes from a second paper."))
    fx.append(field(q, "papers_options", [[A, C]], "The added point comes from a second paper."))

    # H02_Q14: optional per advisor -> added as optional context, not required
    q = "H02_Q14"
    fx.append(point(q, "optional_context",
                    {"text": "The findings concern the four-level graded scheme used in the study, which is not offered as a general standard for graded judgments."},
                    [[span(f"H02_{B}", "The four-level scheme is the one used here; it is not offered as a general standard for graded judgments.")]],
                    "Question asks how far results generalise; advisor called this optional, so it is optional context and not required."))

    # H03_Q03: asks 'where measured so far'; the gold predates the letters study
    q = "H03_Q03"
    ap2 = next(p for p in G[q]["required_propositions"] if p["id"] == "AP2")
    letters = span(f"H03_{C}", "We repeat the topic-matched comparison on a municipal correspondence corpus, scoring a character-trigram verifier and a topic-masked verifier on mixed-subject and subject-matched letter pairs.")
    drop = span(f"H03_{C}", "The character-trigram verifier's accuracy fell 18.0 points under subject matching, whereas the topic-masked verifier's fell 5.5 points.")
    fx.append({"op": "edit_point", "question_id": q, "target": "AP2",
               "old": {"meaning": ap2["meaning"], "evidence_sets": ap2["evidence_sets"]},
               "new": {"meaning": "The loss under topic matching has been measured on a forum corpus with thread-level subject labels and, in a later study, on a municipal letters corpus, where the character-trigram verifier fell 18.0 points under subject matching.",
                       "evidence_sets": [[gold_ev(e) for e in ap2["evidence_sets"][0]] + [letters, drop]]},
               "reason": "Question asks where the loss has been measured so far; a later study (H03 PaperC) measured it on letters."})
    ql1 = G[q]["essential_qualifications"][0]
    fx.append({"op": "edit_point", "question_id": q, "target": "QL1",
               "old": {"text": ql1["text"], "evidence_sets": ql1["evidence_sets"]},
               "new": {"text": "The size of the loss differed between the two corpora, and the letters corpus has only 12 subject categories, so whether other corpora show a similar loss is not known.",
                       "evidence_sets": [[span(f"H03_{C}", "The forum study had reported a 6.5 point drop for its masked verifier, against 28.5 points for its unmasked verifier, so the masked verifier's advantage in resisting subject matching holds in both corpora, though the size of the drop differs."),
                                          span(f"H03_{C}", "The limitation is that the letters corpus has 12 subject categories, so subject-matched pairs cover fewer distinct topics than forum threads do.")]]},
               "reason": "The old qualification ('size on other corpora unknown') is out of date after the letters study."})
    fx.append(ref(q, "Topic-matched evaluation assumes that the thread subject labels describe each post's subject accurately. The loss under topic matching has been measured on a forum corpus with thread-level subject labels and, in a later study, on a municipal letters corpus, where the character-trigram verifier fell 18.0 points. The size of the loss differed between the two corpora, and the letters corpus has only 12 subject categories, so whether other corpora show a similar loss is not known.",
                  "Gold was out of date: it said the loss had been measured on one corpus only."))
    fx.append(field(q, "min_papers", 2, "The revised point needs a second paper."))
    fx.append(field(q, "papers_options", [[A, C]], "The revised point needs a second paper."))

    # H03_Q14: broadened answer, either corpus enough (alternative evidence set); extra qualifications rejected
    q = "H03_Q14"
    fx.append({"op": "add_evidence_set", "question_id": q, "target": "AP1",
               "evidence": [span(f"H03_{C}", "The topic-masking gain reported on forum text appears again on a municipal letters corpus, where the topic-masked verifier loses far less accuracy under subject matching than the character-trigram verifier.")],
               "reason": "Question asks what evidence bears on the claim; the letters replication shows the same pattern. Either corpus is enough."})
    fx.append(ref(q, "The main evidence is that the masked verifier lost much less accuracy between mixed-topic and topic-matched pairs than the unmasked verifier did, on forum text and again in a later study on a municipal letters corpus, together with a worked example in which two authors who both wrote about a school board vote were rejected on remaining tag differences. The paper calls this an inference that goes somewhat beyond the evidence, since the drop does not directly measure how much any score depends on vocabulary. A competing reading, that masking also removes shared register and genre cues, is not ruled out, and masking may discard some style too.",
                  "Broadened to mention the letters replication."))

    # H04_Q14: counting rule is part of how annotators count; evidence already gold
    q = "H04_Q14"
    fx.append(point(q, "required_propositions",
                    {"id": "AP4", "meaning": "The guide counts every unsupported step a text contains, not only the one intended flaw, so counts can exceed one per unsound text."},
                    [[gold_ev("H04:E068"), gold_ev("H04:E069")]],
                    "The counting rule is part of how annotators count; its evidence (H04:E068, E069) was already in the gold."))
    fx.append(ref(q, G[q]["reference_answer"] + " The guide counts every unsupported step a text contains, not only the one intended flaw, so counts can exceed one per unsound text.",
                  "States the added point."))

    # H05_Q12: asks what journals could require; the checklist study proposes more
    q = "H05_Q12"
    fx.append(point(q, "required_propositions",
                    {"id": "AP2", "meaning": "Journals could also ask for the reporting checklist items at submission and use the score as a check before publication, and data-sharing guidance could require a codebook with the data."},
                    [[span(f"H05_{C}", "The results suggest, going somewhat beyond the evidence, that journals could ask for the checklist items at submission and use the score as a check before publication."),
                      span(f"H05_{C}", "Guidance on data sharing might also require a codebook with the data, since shared data helped least where the methods were thinnest.")]],
                    "Question asks what journals could require; the checklist study (H05 PaperC) proposes more."))
    fx.append(ref(q, "Journals could ask authors to state parameter settings, not only the software name. A later checklist study adds that journals could ask for the reporting checklist items at submission and use the score as a check before publication, and that data-sharing guidance could require a codebook with the data. These are inferences that have not been tested as interventions, so whether they would raise the reproduction rate is unknown.",
                  "States the added point."))
    fx.append(field(q, "min_papers", 2, "The added point comes from a second paper."))
    fx.append(field(q, "papers_options", [[A, C]], "The added point comes from a second paper."))

    # H08_Q17: asks what would need to be tested
    q = "H08_Q17"
    fx.append(point(q, "required_propositions",
                    {"id": "AP4", "meaning": "A test should measure engagement beyond clicks on lower ranks, report results by query family, and be run on platforms other than the one studied."},
                    [[gold_ev("H08:E111"),
                      span(f"H08_{C}", "Any evaluation of inspiration should therefore report results by query family, since a single pooled figure could hide the difference between the kinds of search.")]],
                    "Question asks what would need to be tested; the logged-session study states it."))
    fx.append(ref(q, G[q]["reference_answer"] + " A further test should measure engagement beyond clicks on lower ranks, report results by query family, and be run on platforms other than the one studied.",
                  "States the added point."))

    # H08_Q24: the aggregate click finding answers the question directly (P04 addition not accepted)
    q = "H08_Q24"
    fx.append(point(q, "required_propositions",
                    {"id": "AP5", "meaning": "Across both query families, the page that scored higher on inspiration value did not draw more exploratory clicks than the keyword page, against the earlier expectation."},
                    [[span(f"H08_{C}", "Taken across both query families, the diversity-ranked page did not draw more exploratory engagement than the keyword page."),
                      span(f"H08_{C}", "This result runs against the expectation from the earlier study that an engine scoring higher on inspiration value should also draw users into more exploratory engagement.")]],
                    "The aggregate click finding answers how inspiration relates to clicks."))
    fx.append(ref(q, G[q]["reference_answer"] + " Across both query families, the page that scored higher on inspiration value also did not draw more exploratory clicks than the keyword page.",
                  "States the added point."))

    # H06_Q15: the paper itself says the fixed grouping qualifies the definitions asked for
    q = "H06_Q15"
    fx.append(point(q, "essential_qualifications",
                    {"text": "Group membership was fixed when the observation window opened, so a finding reproduced or disputed later in the window stayed in the group it had at the start."},
                    [[span(f"H06_{B}", "Group membership was fixed when the window opened, so a finding replicated or disputed later stayed in the group it had at the start.")]],
                    "Question asks for the definitions; the paper says the fixed grouping qualifies them."))
    fx.append(ref(q, G[q]["reference_answer"] + " Group membership was fixed when the window opened, so a finding reproduced or disputed later stayed in its starting group.",
                  "States the added qualification."))

    for i, f in enumerate(fx, 1):
        f.update(id=f"R{i:03d}", **WHO)

    # H06_Q25: the evidence sentence names Table 3, but the 1.5-1.7 ratios come from Table 2 (proposed only)
    T2 = "**Table 2.** Mean lag to first citing edit"
    t2 = [span("H06_PaperB", "**Table 2.** Mean lag to first citing edit (months) by finding group and subject area in the revision-history analysis."),
          span("H06_PaperB", "| Finding group | materials chemistry | Δ materials chemistry | field ecology | Δ field ecology | clinical genetics | Δ clinical genetics |", after=T2),
          span("H06_PaperB", "| replicated findings | 8.2 | – | 11.5 | – | 6.7 | – |", after=T2),
          span("H06_PaperB", "| unreplicated findings | 13.6 | +5.4 | 18.9 | +7.4 | 9.8 | +3.1 |", after=T2)]
    # the header row is the same in Table 2 and Table 3, so rows are located inside Table 2 only
    fx.append({"id": f"R{len(fx) + 1:03d}", "op": "add_evidence_set", "question_id": "H06_Q25", "target": "AP2",
               "evidence": t2, "status": "proposed", "found_by": "advisor review: wrong table reference in H06 PaperB",
               "reason": "The only evidence sentence credits the 1.5-1.7 ratio to Table 3; the ratios come from Table 2 (13.6/8.2, 18.9/11.5, 9.8/6.7). Lets an answer that cites Table 2 count."})

    spec["fixes"] += fx
    spec["version"] = "3"
    spec["primary_exclusions"] = {
        "H01_Q03": "Ambiguous: names no study and fits two studies with different answers; rewording would mean rerunning every system.",
        "H05_Q04": "Ambiguous: 'those measurements across research fields' also fits the collection-wide reading with different rates.",
        "H08_Q07": "Ambiguous: a second study recommends different records for the same general question."}
    spec["review_v1"] = {
        "date": "2026-12-11", "decided_by": WHO["decided_by"], "consulted": "advisor", "rule": RULE,
        "sheet": "runs/kgbench/validation/validation_v1/proposals.review.md",
        "accepted": ["H01_Q23", "H02_Q06", "H02_Q14 (as optional context)", "H03_Q03", "H03_Q14 (broadened point and answer; its three extra qualifications rejected)",
                     "H04_Q14", "H05_Q12", "H08_Q17", "H08_Q24 (aggregate point only)", "H06_Q15"],
        "rejected_not_asked_for": ["H01_Q15", "H01_Q25", "H02_Q05", "H02_Q10", "H04_Q02", "H07_Q05", "H07_Q10", "H07_Q26", "H08_Q20", "H09_Q19"],
        "rejected_closer_calls": {"H02_Q13": "Shared-scheme effect could count as a mechanism, but H02_Q14 already tests it.",
                                  "H07_Q20": "'Compare' is satisfied by correctness; unsupported-claim rates would be a new required point."},
        "kept": {"H01_Q13": "Validator output failed its checks twice; the blind reading agrees with the gold.",
                 "H06_Q16": "Not a contradiction: H06 PaperB says the fixed grouping qualifies the definitions; the gold matches the method section.",
                 "H06_Q22": "Proposed caveat is speculation; nothing suggests the reproduction came after the window opened.",
                 "H05_Q08": "Gold kept; the misquoting passage and the 'implies' passage are not in its evidence."},
        "excluded_from_primary": ["H01_Q03", "H05_Q04", "H08_Q07"],
        "source_errors_noted": {"H06_PaperB": "Discussion credits the 1.5-1.7 ratio to Table 3; it comes from Table 2. Affects H06_Q25 evidence (proposed extra set)."},
        "note": "Passage references were checked against the papers by Claude; quotes are located by code."}
    FIXES.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
    applied = kgbench.load_global(REPO / "runs/kgbench", fixes=FIXES)[3]["gold_fixes"]
    print(len(fx), "fixes written;", len(applied["applied"]), "applied in total;", "exclusions", sorted(applied["primary_exclusions"]))


if __name__ == "__main__":
    main()
