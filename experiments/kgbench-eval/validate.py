"""Validation steps 2-4 for the kgbench gold: corpus-wide, per question, never changing gold.json.

  step 2  interpret  - Haiku reads the question and the passages found WITHOUT the gold (blind search and
                       system-cited passages) and says what the question asks and which readings it allows.
                       It never sees the reference answer, the gold points, the gold evidence or the paper ids.
  step 3  compare    - Haiku sees the gold, the step-2 reading and every new candidate passage; it labels each
                       passage and makes ONE decision: KEEP, EXTEND_EVIDENCE, REVISE_GOLD, AMBIGUOUS, UNRESOLVED
                       or EXCLUDE_FROM_PRIMARY.
  step 5  verify     - a separate Haiku call sees only one proposed evidence set (point, study titles, quotes)
                       and says full / partial / no; only "full" sets are accepted_by_check.
  step 4  check      - code checks every output (ids, labels, decision consistency) and turns every proposed new
                       evidence quote into exact paper offsets; a quote that is not in the passage is dropped.
                       A failed check gets one repair call; still failing -> UNRESOLVED.

Papers are shown by title (S1, S2 ...) and passages as P01 ...: no paper ids, no group names, no question ids
reach the model. Calls are cached (a rerun costs nothing) and logged by evqa.llm.

usage (repo .venv):  python validate.py CANDIDATES.json OUT_DIR [--only H01_Q02 ...] [--workers 10]
Writes OUT_DIR/<qid>.json per question and OUT_DIR/summary.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "backend"), str(REPO / "services/thesis-scorer/src")]

from evqa import llm  # noqa: E402
from thesis_scorer import kgbench  # noqa: E402

MODEL = "claude-haiku-5-5"
VERSION = "kgval-v1"
DECISIONS = ["KEEP", "EXTEND_EVIDENCE", "REVISE_GOLD", "AMBIGUOUS", "UNRESOLVED", "EXCLUDE_FROM_PRIMARY"]
LABELS = ["irrelevant", "other_scope", "supports_point", "supports_point_jointly", "adds_qualification",
          "other_reading", "contradicts", "shows_gold_incomplete", "unclear"]
ASKS = ["one_study", "general", "comparison", "all_studies"]

INTERPRET_SYSTEM = """Task: read one question and a set of numbered passages from research papers. Work out what the question asks and which studies in the passages could answer it. Do not answer the question.

Input:
- question: the question text, exactly as a reader would ask it.
- passages: each has an id (P..), a study (S..) with its title, the section it comes from, and its text. A keyword search found them, so many are off topic.

Output fields:
- asks_for: "one_study" (about the findings or methods of one particular study), "general" (a concept, definition or practice not tied to one study), "comparison" (compare studies or results), "all_studies" (what has been found across studies).
- interpretations: one entry per reasonable reading of the question. scope: which study or kind of finding the reading refers to (at most 25 words). passage_ids: the passages that answer the question under this reading. answer_gist: the answer under this reading (at most 30 words).
- materially_different_answers: true only when two readings give answers that disagree or concern different results.
- candidates_sufficient: false when no passage answers the question under any reading, or a part the question asks for is missing.
- uncertain: true when you cannot decide between one reading and several.

Rules:
- Passages that give the same answer form one reading, even when they come from different studies.
- A passage that shares words with the question but is about a different subject is not a reading. Leave it out.
- Make two readings only when the wording fits two studies equally well and their answers differ.
- At most 3 readings. Use only passage ids from the input.

Example 1 (normal case).
question: What share of misspelled queries does a dictionary-based corrector fix?
P01 (S1 "Dictionary Correction for Query Spelling"): The dictionary corrector fixed 64 % of misspelled queries.
P02 (S2 "Image Search Logs"): Users rarely retype misspelled queries in image search.
output: {"asks_for":"one_study","interpretations":[{"scope":"The dictionary corrector study","passage_ids":["P01"],"answer_gist":"It fixed 64 % of misspelled queries."}],"materially_different_answers":false,"candidates_sufficient":true,"uncertain":false}

Example 2 (two studies fit and disagree).
question: How much does query expansion improve recall on news articles?
P01 (S1 "Query Expansion for News Search"): Expansion raised recall by 6 points on the news set.
P02 (S2 "Query Expansion Revisited on a Second News Corpus"): On the second news corpus the gain was 2 points.
output: {"asks_for":"one_study","interpretations":[{"scope":"The original news search study","passage_ids":["P01"],"answer_gist":"About 6 points."},{"scope":"The repeat study on a second news corpus","passage_ids":["P02"],"answer_gist":"About 2 points."}],"materially_different_answers":true,"candidates_sufficient":true,"uncertain":false}

Example 3 (two studies, same answer).
question: When is a search query counted as long?
P01 (S1 "Query Length and Ranking"): A query is long when it has more than five terms.
P02 (S2 "Long Queries in Legal Search"): Following earlier work, long queries are those with more than five terms.
output: {"asks_for":"general","interpretations":[{"scope":"Definition of a long query","passage_ids":["P01","P02"],"answer_gist":"More than five terms."}],"materially_different_answers":false,"candidates_sufficient":true,"uncertain":false}

Example 4 (nothing answers).
question: What did the annotation of the spelling study cost?
P01 (S1 "Dictionary Correction for Query Spelling"): Two annotators labelled 500 queries.
output: {"asks_for":"one_study","interpretations":[],"materially_different_answers":false,"candidates_sufficient":false,"uncertain":false}"""

INTERPRET_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["asks_for", "interpretations", "materially_different_answers", "candidates_sufficient", "uncertain"],
    "properties": {
        "asks_for": {"type": "string", "enum": ASKS},
        "interpretations": {"type": "array", "maxItems": 3, "items": {
            "type": "object", "additionalProperties": False, "required": ["scope", "passage_ids", "answer_gist"],
            "properties": {"scope": {"type": "string"}, "passage_ids": {"type": "array", "items": {"type": "string"}},
                           "answer_gist": {"type": "string"}}}},
        "materially_different_answers": {"type": "boolean"},
        "candidates_sufficient": {"type": "boolean"},
        "uncertain": {"type": "boolean"}}}

COMPARE_SYSTEM = """Task: check an existing answer key (the gold) for one question against new passages from the whole paper collection. Label each new passage, then make one decision for the question.

Input:
- question: the question text.
- gold.reference_answer: the expected answer.
- gold.points: what a correct answer must state. Each has an id, a meaning and evidence_sets (lists of gold evidence ids: all ids in one set are needed together; any one set is enough).
- gold.qualifications: limits a correct answer must keep (id, text, evidence_sets).
- gold.unjustified: conclusions a correct answer must not draw.
- gold_evidence: the passages the gold cites (id G.., study, text).
- reading: an independent reading of the question, made without the gold.
- passages: new passages (id P.., study, section, text). The gold does not cite them. Passages the gold already cites are not shown again; do not label them.

Labels:
- irrelevant: off topic.
- other_scope: on the topic, but about a different study, experiment, dataset or condition than the question asks about.
- supports_point: on its own, states a gold point for the same study and conditions. Give the point id.
- supports_point_jointly: states a gold point only together with other passages. Give the point id.
- adds_qualification: states a limit that a correct answer must include and the gold lacks.
- other_reading: answers a different reasonable reading of the question.
- contradicts: same study and conditions, but conflicts with the gold.
- shows_gold_incomplete: states something the question asks for that the gold leaves out.
- unclear: not enough context to decide.

Decisions:
- KEEP: the gold is correct, and no new passage needs to be added.
- EXTEND_EVIDENCE: the gold is correct, and new passages also support one or more points. List them in new_evidence.
- REVISE_GOLD: the gold is wrong, incomplete, or misses a needed qualification. Describe each change in revisions.
- AMBIGUOUS: the question fits two readings with materially different answers, and the gold covers only one.
- UNRESOLVED: the passages are not enough to judge the gold.
- EXCLUDE_FROM_PRIMARY: the question cannot be scored fairly with this kind of gold.

Rules:
- A different number from a different study or experiment is other_scope, not contradicts.
- The same number or wording from a different study does not support a point about this study.
- A paper that restates another study's finding supports the point, unless the question asks for the original source.
- Several studies on the same topic do not make a question ambiguous when the wording points to one of them.
- new_evidence: each entry is one new way to support a point, and its items together must be enough to state the point. Each item has a passage id and a quote copied exactly from that passage (the one or two sentences that carry the point). An item may also be a gold evidence id (G..) with quote "", when a new passage supports the point only together with it.
- Label every passage exactly once. Give a reason of at most 20 words for every label except irrelevant (use "" there).
- decision_reason: at most 40 words.

Example 1 (different number, other study: KEEP).
question: How much does query expansion improve recall on news articles?
gold.points: [{"id":"AP1","meaning":"Expansion raised recall by 6 points on the news set.","evidence_sets":[["G1"]]}]
reading: one reading, the original news search study.
P01 (S2 "Query Expansion Revisited on a Second News Corpus"): On the second news corpus the gain was 2 points.
output: {"labels":[{"passage_id":"P01","label":"other_scope","point":null,"reason":"Repeat study on another corpus; the question's wording points to the original news set."}],"decision":"KEEP","new_evidence":[],"revisions":[],"decision_reason":"The gold answers the original study; the repeat study reports a different experiment."}

Example 2 (a restatement supports a point: EXTEND_EVIDENCE).
question: When is a search query counted as long?
gold.points: [{"id":"AP1","meaning":"A query is long when it has more than five terms.","evidence_sets":[["G1"]]}]
P01 (S2 "Long Queries in Legal Search"): Following earlier work, long queries are those with more than five terms. We use the same cut-off.
output: {"labels":[{"passage_id":"P01","label":"supports_point","point":"AP1","reason":"States the same definition."}],"decision":"EXTEND_EVIDENCE","new_evidence":[{"point":"AP1","items":[{"passage_id":"P01","quote":"Following earlier work, long queries are those with more than five terms."}]}],"revisions":[],"decision_reason":"The gold is correct; a second paper states the same definition."}

Example 3 (two readings: AMBIGUOUS).
question: How large was the recall gain from query expansion?
gold.points: [{"id":"AP1","meaning":"Expansion raised recall by 6 points on the news set.","evidence_sets":[["G1"]]}]
reading: two readings, the original news study (6 points) and a later study on web pages (2 points); materially different.
P01 (S3 "Query Expansion for Web Pages"): On web pages expansion raised recall by 2 points.
output: {"labels":[{"passage_id":"P01","label":"other_reading","point":null,"reason":"The question names no collection; this study answers it with a different gain."}],"decision":"AMBIGUOUS","new_evidence":[],"revisions":[],"decision_reason":"The wording fits both studies, which report different gains; the gold covers only the news study."}"""

COMPARE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["labels", "decision", "new_evidence", "revisions", "decision_reason"],
    "properties": {
        "labels": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["passage_id", "label", "point", "reason"],
            "properties": {"passage_id": {"type": "string"}, "label": {"type": "string", "enum": LABELS},
                           "point": {"type": ["string", "null"]}, "reason": {"type": "string"}}}},
        "decision": {"type": "string", "enum": DECISIONS},
        "new_evidence": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["point", "items"],
            "properties": {"point": {"type": "string"}, "items": {"type": "array", "minItems": 1, "items": {
                "type": "object", "additionalProperties": False, "required": ["passage_id", "quote"],
                "properties": {"passage_id": {"type": "string"}, "quote": {"type": "string"}}}}}}},
        "revisions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["target", "problem", "proposed_text"],
            "properties": {"target": {"type": "string"}, "problem": {"type": "string"},
                           "proposed_text": {"type": "string"}}}},
        "decision_reason": {"type": "string"}}}

VERIFY_SYSTEM = """Task: decide whether a set of quotes, read together, states one point about a study.

Input:
- question: the question the point helps answer.
- point: the statement to check.
- about: the papers the existing answer key used for this point (titles).
- quotes: one or more quotes, each with the title of the paper it comes from.

Output fields:
- verdict: "full" when the quotes together state every part of the point, for the same study and conditions; "partial" when they state only some parts or state it more weakly; "no" when they do not state it, or state it about a different study or condition.
- missing: the part of the point the quotes do not state, at most 20 words ("" for full).

Rules:
- If the point is a definition, a concept or a general statement, a quote from any paper that states it counts.
- If the point reports one study's own result, number, design or conclusion, the quote must come from that study or clearly refer to it; the same statement about another study is "no".
- Numbers, conditions and directions (more or less, both ways or one way) must all be stated.
- Judge only what the quotes say, not what you know.

Example 1.
question: How well does a dictionary corrector fix misspelled queries?
point: The corrector fixed 64 % of misspelled queries, and it was tested on English queries only.
about: "Dictionary Correction for Query Spelling"
quotes: ("Dictionary Correction for Query Spelling") The dictionary corrector fixed 64 % of misspelled queries.
output: {"verdict":"partial","missing":"That it was tested on English queries only."}

Example 2.
question: How much does query expansion improve recall on news articles?
point: Expansion raised recall by 6 points on the news set.
about: "Query Expansion for News Search"
quotes: ("Query Expansion Revisited on a Second News Corpus") The original study found a 6-point recall gain from expansion on its news set.
output: {"verdict":"full","missing":""}

Example 3.
question: How much does query expansion improve recall on news articles?
point: Expansion raised recall by 6 points on the news set.
about: "Query Expansion for News Search"
quotes: ("Query Expansion for Web Pages") Expansion raised recall by 6 points on web pages.
output: {"verdict":"no","missing":"The result is for web pages in another study, not the news set."}

Example 4.
question: When is a search query counted as long?
point: A query is long when it has more than five terms.
about: "Query Length and Ranking"
quotes: ("Long Queries in Legal Search") We call a query long when it has more than five terms.
output: {"verdict":"full","missing":""}"""

VERIFY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["verdict", "missing"],
                 "properties": {"verdict": {"type": "string", "enum": ["full", "partial", "no"]},
                                "missing": {"type": "string"}}}

REPAIR = ("\n\nYour previous output for this input failed these checks:\n{fails}\n\nPrevious output:\n{prev}\n\n"
          "Return a corrected output for the same input.")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def title(paper: str) -> str:
    m = re.search(r"^# (.+)$", paper, re.M)
    return m.group(1).strip() if m else "untitled"


def section(paper: str, start: int) -> str:
    heads = [m.group(1).strip() for m in re.finditer(r"^#{2,} (.+)$", paper[:start], re.M)]
    return heads[-1] if heads else ""


def check_interpret(out: dict, shown: set[str]) -> list[str]:
    fails = []
    for r in out["interpretations"]:
        bad = [p for p in r["passage_ids"] if p not in shown]
        if bad:
            fails.append(f"passage ids not in the input: {bad}")
    if len(out["interpretations"]) > 3:
        fails.append("more than 3 interpretations")
    return fails


def check_compare(out: dict, passages: dict[str, dict], points: set[str], gold_ids: set[str],
                  hidden: set[str]) -> list[str]:
    """`hidden`: passage ids the gold already cites (not shown in this step); labels for them are dropped."""
    fails = []
    out["labels"] = [l for l in out["labels"] if l["passage_id"] not in hidden]
    got = Counter(l["passage_id"] for l in out["labels"])
    if set(got) != set(passages) or any(n > 1 for n in got.values()):
        fails.append(f"label every passage exactly once; missing {sorted(set(passages) - set(got))}, "
                     f"unknown {sorted(set(got) - set(passages))}, repeated {sorted(p for p, n in got.items() if n > 1)}")
    label = {l["passage_id"]: l for l in out["labels"]}
    for l in out["labels"]:
        if l["label"].startswith("supports_point") and l["point"] not in points:
            fails.append(f"{l['passage_id']}: label {l['label']} needs a gold point id, got {l['point']!r}")
    for e in out["new_evidence"]:
        if e["point"] not in points:
            fails.append(f"new_evidence point {e['point']!r} is not a gold point id")
        if all(it["passage_id"] in gold_ids for it in e["items"]):
            fails.append(f"new_evidence for {e['point']} uses only gold evidence; it needs a new passage")
        for it in e["items"]:
            pid = it["passage_id"]
            if pid in gold_ids:
                continue
            if pid not in passages:
                fails.append(f"new_evidence passage {pid} is not in the input")
            elif not label.get(pid, {}).get("label", "").startswith("supports_point"):
                fails.append(f"new_evidence passage {pid} is not labelled supports_point or supports_point_jointly")
            elif kgbench.locate(it["quote"], passages[pid]["text"]) is None:
                fails.append(f"new_evidence quote for {pid} is not an exact, unique part of that passage")
    d = out["decision"]
    if d == "EXTEND_EVIDENCE" and not out["new_evidence"]:
        fails.append("EXTEND_EVIDENCE needs new_evidence")
    if d != "EXTEND_EVIDENCE" and out["new_evidence"]:
        fails.append(f"new_evidence is only for EXTEND_EVIDENCE, decision is {d}")
    if d == "REVISE_GOLD" and not out["revisions"]:
        fails.append("REVISE_GOLD needs revisions")
    if d == "KEEP" and out["revisions"]:
        fails.append("KEEP must have no revisions")
    return fails


def ask(lm, system: str, user: str, schema: dict, step: str, check) -> tuple[dict | None, list[dict]]:
    """One call, then at most one repair call with the failed checks. Returns (output or None, attempts)."""
    attempts, prompt = [], user
    for _ in range(2):
        try:
            out = llm.call(lm, system, prompt, schema, step=step)
        except llm.LLMError as e:
            attempts.append({"error": str(e)[:300]})
            continue
        fails = check(out)
        attempts.append({"output": out, "fails": fails})
        if not fails:
            return out, attempts
        prompt = user + REPAIR.format(fails="\n".join(f"- {f}" for f in fails), prev=json.dumps(out))
    return None, attempts


def validate(qid: str, cq: dict, gold: dict, evidence: dict, papers: dict, lm) -> dict:
    cands = sorted(cq["candidates"], key=lambda c: (c["paper"], c["start"]))
    studies = {pid: f"S{i}" for i, pid in enumerate(sorted({c["paper"] for c in cands} |
                                                         {evidence[e]["paper_id"] for e in cq["gold_evidence"]},
                                                         key=lambda p: title(papers[p])), 1)}
    pas = {}
    for i, c in enumerate(cands, 1):
        pas[f"P{i:02d}"] = {**c, "text": papers[c["paper"]][c["start"]:c["end"]]}

    def show(pid: str) -> str:
        c = pas[pid]
        return (f"{pid} ({studies[c['paper']]} \"{title(papers[c['paper']])}\"; section: {section(papers[c['paper']], c['start'])}):\n"
                f"{c['text'].strip()}")

    # step 2: blind reading (no gold-aware-only passages, no gold)
    shown2 = [p for p, c in pas.items() if set(c["ranks"]) & {"blind", "system_cited"}]
    user2 = f"question: {cq['question']}\n\npassages:\n\n" + "\n\n".join(show(p) for p in shown2)
    reading, att2 = ask(lm, INTERPRET_SYSTEM, user2, INTERPRET_SCHEMA, f"{VERSION}-interpret",
                        lambda o: check_interpret(o, set(shown2)))

    # step 3: compare with gold; only passages that are not already gold evidence are labelled
    new = {p: c for p, c in pas.items() if not c["in_gold"]}
    gid = {e: f"G{i}" for i, e in enumerate(sorted(cq["gold_evidence"]), 1)}
    points = [{"id": p["id"], "meaning": p["meaning"], "evidence_sets": [[gid[e] for e in s] for s in p["evidence_sets"]]}
              for p in gold.get("required_propositions", [])]
    quals = [{"id": f"QL{i}", "text": q["text"], "evidence_sets": [[gid[e] for e in s] for s in q["evidence_sets"]]}
             for i, q in enumerate(gold.get("essential_qualifications", []), 1)]
    point_ids = {p["id"] for p in points} | {q["id"] for q in quals}
    g = {"reference_answer": gold["reference_answer"], "points": points, "qualifications": quals,
         "unjustified": gold.get("unjustified_conclusions", [])}
    gev = "\n\n".join(f"{gid[e]} ({studies[evidence[e]['paper_id']]} \"{title(papers[evidence[e]['paper_id']])}\"):\n"
                      f"{evidence[e]['quote'].strip()}" for e in sorted(gid))
    user3 = (f"question: {cq['question']}\n\ngold: {json.dumps(g, ensure_ascii=False)}\n\ngold_evidence:\n\n{gev}\n\n"
             f"reading: {json.dumps(reading, ensure_ascii=False) if reading else 'not available'}\n\n"
             f"passages:\n\n" + ("\n\n".join(show(p) for p in new) or "(none)"))
    verdict, att3 = ask(lm, COMPARE_SYSTEM, user3, COMPARE_SCHEMA, f"{VERSION}-compare",
                        lambda o: check_compare(o, new, point_ids, set(gid.values()), set(pas) - set(new)))

    # step 4: resolve quotes to exact paper offsets (code, not the model)
    new_sets, by_gid = [], {v: k for k, v in gid.items()}
    for e in (verdict or {}).get("new_evidence", []):
        items = []
        for it in e["items"]:
            if it["passage_id"] in by_gid:
                ev = evidence[by_gid[it["passage_id"]]]
                items.append({"gold_evidence": ev["id"], "paper": ev["paper_id"], "start": ev["start"],
                              "end": ev["end"], "quote": ev["quote"], "other_group": ev["paper_id"].split("_")[0] != cq["group"],
                              "candidate_sources": ["gold"]})
                continue
            c = new[it["passage_id"]]
            s, t = kgbench.locate(it["quote"], c["text"])
            start, end = c["start"] + s, c["start"] + t
            assert papers[c["paper"]][start:end] == c["text"][s:t]
            items.append({"paper": c["paper"], "start": start, "end": end, "quote": papers[c["paper"]][start:end],
                          "other_group": c["other_group"], "candidate_sources": sorted(c["ranks"])})
        # independent check: does the set alone state the whole point? (no comparer rationale is shown)
        meaning = next((x.get("meaning") or x.get("text") for x in points + quals if x["id"] == e["point"]), "")
        about = sorted({title(papers[evidence[by_gid[g]]["paper_id"]])
                        for x in points + quals if x["id"] == e["point"] for st in x["evidence_sets"] for g in st})
        user4 = (f"question: {cq['question']}\npoint: {meaning}\nabout: " + "; ".join(f'"{t}"' for t in about) + "\nquotes:\n" +
                 "\n".join(f'("{title(papers[i["paper"]])}") {i["quote"].strip()}' for i in items))
        check4, att4 = ask(lm, VERIFY_SYSTEM, user4, VERIFY_SCHEMA, f"{VERSION}-verify", lambda o: [])
        new_sets.append({"point": e["point"], "evidence_set": items,
                         "verify": check4["verdict"] if check4 else "failed",
                         "verify_missing": check4["missing"] if check4 else None,
                         "accepted_by_check": bool(check4) and check4["verdict"] == "full"})

    decision = verdict["decision"] if verdict else "UNRESOLVED"
    return {
        "question_id": qid, "generation_group": cq["group"], "question": cq["question"],
        "question_text_unchanged": True, "validation_version": VERSION, "model": MODEL,
        "decision": decision,
        "decision_reason": verdict["decision_reason"] if verdict else "validator output failed the checks twice",
        "review_required": decision != "KEEP",
        "primary_evaluation_eligible": decision not in ("AMBIGUOUS", "EXCLUDE_FROM_PRIMARY", "UNRESOLVED"),
        "reading": reading, "labels": verdict["labels"] if verdict else None,
        "passages": {p: {k: c[k] for k in ("paper", "start", "end", "group", "other_group", "in_gold", "ranks")}
                     for p, c in pas.items()},
        "study_labels": studies, "shown_to_interpret": shown2,
        "proposed_evidence_sets": new_sets, "proposed_revisions": verdict["revisions"] if verdict else [],
        "attempts": {"interpret": att2, "compare": att3},
        "annotation_completeness": "non_exhaustive"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()

    cand = json.loads(a.candidates.read_text())
    gold, evidence, papers, corpus = kgbench.load_global(REPO / "runs/kgbench",
                                                         fixes=REPO / "runs/kgbench/validation/gold_fixes.json")
    if corpus["sha256"] != cand["corpus"]["sha256"]:
        sys.exit("candidates were made for another corpus version: rerun candidates.py")
    by_id = {q["question_id"]: q for q in gold}
    qids = a.only or sorted(cand["questions"])
    lm = llm.ClaudeCode(MODEL)
    a.out.mkdir(parents=True, exist_ok=True)

    def one(qid: str) -> dict:
        rec = validate(qid, cand["questions"][qid], by_id[qid], evidence, papers, lm)
        (a.out / f"{qid}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        print(qid, rec["decision"], len(rec["proposed_evidence_sets"]), flush=True)
        return rec

    recs = llm.pmap(one, qids, workers=a.workers)
    summary = {
        "validation_version": VERSION, "model": MODEL, "questions": len(recs),
        "corpus_sha256": corpus["sha256"], "gold_sha256": corpus["gold"],
        "gold_fixes_sha256": corpus["gold_fixes"]["sha256"], "candidates_file": str(a.candidates),
        "candidates_sha256": hashlib.sha256(a.candidates.read_bytes()).hexdigest(),
        "candidate_search": cand["search"],
        "prompt_sha256": {"interpret": sha(INTERPRET_SYSTEM + json.dumps(INTERPRET_SCHEMA)),
                          "compare": sha(COMPARE_SYSTEM + json.dumps(COMPARE_SCHEMA)),
                          "verify": sha(VERIFY_SYSTEM + json.dumps(VERIFY_SCHEMA))},
        "decisions": dict(Counter(r["decision"] for r in recs)),
        "label_counts": dict(Counter(l["label"] for r in recs for l in r["labels"] or [])),
        "proposed_evidence_sets": sum(len(r["proposed_evidence_sets"]) for r in recs),
        "sets_passing_verify": sum(s["accepted_by_check"] for r in recs for s in r["proposed_evidence_sets"]),
        "verify_verdicts": dict(Counter(s["verify"] for r in recs for s in r["proposed_evidence_sets"])),
        "proposed_cross_group_sets": sum(any(i["other_group"] for i in s["evidence_set"])
                                         for r in recs for s in r["proposed_evidence_sets"]),
        "proposed_revisions": sum(len(r["proposed_revisions"]) for r in recs),
        "repairs": sum(len(r["attempts"][k]) > 1 for r in recs for k in ("interpret", "compare")),
        "failed_checks_twice": sum(r["labels"] is None for r in recs)}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
