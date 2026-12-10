"""Score every system's answers on one question set against the code-made gold. No model call.

    python experiments/compiler-eval/score.py fresh      # writes runs/compiler/fresh/scores.json and scores.md

Per question and system (read from runs/compiler/<set>/<system>/):
- correct: the stated answer equals the gold answer (value, change, winner, list, or an abstention when the gold
  says "not reported").
- evidence: every gold answer fact is backed by a cited source span that holds the fact's number (same paper,
  same value, the gold number span inside the cited span).
  For a ranking the winner must also be named for the gold number: a right name read off another number is not
  backed.
- sufficient: every fact of the gold candidate set (for a ranking or a list: all candidates, not only the winner)
  is among the spans the system considered.
- outcome: fsc (fully supported correct: correct + evidence + sufficient; a right abstention counts),
  correct_unsupported (right answer, evidence or candidate set incomplete; "+q" when the system itself said the
  result is limited), wrong, abstained (the gold has an answer and the system gave none).
- an unsupported claim is an answer given without qualification that is wrong or correct_unsupported.
- recall: share of gold candidate facts whose number lies in a source region the system read.
- calls, tokens in/out, seconds: real model calls of the run (cache replays are listed apart).
"""
from __future__ import annotations

import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "runs" / "compiler"
ABSTAIN = ("not_established", "not_reported", "not_found", "freeform", "unresolved")


def dec(x) -> Decimal | None:
    m = re.search(r"[-−+]?\d+(?:,\d{3})*(?:\.\d+)?", str(x))
    if not m:
        return None
    try:
        return Decimal(m.group().replace(",", "").replace("−", "-"))
    except InvalidOperation:
        return None


def toks(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", str(s).lower()))


def same_name(gold: str, got: str) -> bool:
    g, a = toks(gold), toks(got)
    return bool(g) and bool(a) and (g <= a or a <= g)


# ------------------------------------------------------------------ adapters -> one common shape
def blank() -> dict:
    return {"present": True, "abstain": False, "abstain_kind": "", "qualified": False, "values": [], "change": None,
            "winner": None, "winner_value": None, "items": [], "used": [], "considered": [], "regions": [], "calls": 0, "replays": 0,
            "tokens_in": 0, "tokens_out": 0, "seconds": 0.0, "text": ""}


def from_compiler(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    n = blank()
    st = d["status"]
    n["abstain"], n["abstain_kind"], n["qualified"] = st in ABSTAIN, st if st in ABSTAIN else "", st == "qualified"
    a = d.get("answer") or {}
    n["values"] = a.get("values") or [p[1] for p in a.get("points") or []]
    n["change"], n["winner"] = a.get("change"), a.get("winner")
    if n["winner"]:
        ranking = dict(a.get("ranking") or []) or a.get("values") or {}
        n["winner_value"] = ranking.get(n["winner"]) if isinstance(ranking, dict) else None
    n["items"] = a.get("items") or a.get("tie") or []
    span = lambda r: {"paper": r["paper"], "start": r["start"], "end": r["end"], "value": r["value"]}   # noqa: E731
    n["used"] = [span(r) for r in d.get("used") or []]
    n["considered"] = [span(r) for r in d.get("considered") or []]
    n["regions"] = list(d.get("bound") or {})
    t = d["cost"]["total"]
    n.update(calls=t.get("calls", 0), replays=t.get("cache_hits", 0), tokens_in=t.get("prompt_tokens", 0),
             tokens_out=t.get("completion_tokens", 0), seconds=d.get("seconds", 0.0), text=d.get("sentence", ""))
    return n


def from_minimal(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    n = blank()
    f = d["final"]
    kind = f.get("kind")
    n["abstain"] = kind in ("not_reported", "unresolved")
    n["abstain_kind"] = kind if n["abstain"] else ""
    n["values"] = [f["value"]] if kind == "lookup" else f.get("values") or []
    n["change"], n["winner"], n["items"] = f.get("change"), f.get("winner"), f.get("items") or []
    if n["winner"] and f.get("ranking"):
        n["winner_value"] = f["ranking"][0].get("value")
    for c in d.get("claims") or []:
        if c.get("_usable") and c.get("_anchor"):
            n["used"].append({"paper": c.get("_paper"), "start": c["_anchor"][0], "end": c["_anchor"][1],
                              "value": str(dec(c.get("value")))})
    n["considered"] = list(n["used"])
    n["regions"] = d.get("regions") or []
    for step in d["llm"].values():
        n["calls"] += step.get("calls", 0)
        n["replays"] += step.get("cache_hits", 0)
        n["tokens_in"] += step.get("prompt_tokens", 0)
        n["tokens_out"] += step.get("completion_tokens", 0)
    n["seconds"], n["text"] = d.get("seconds", 0.0), f.get("text", "")
    return n


def from_research(path: Path) -> dict:
    """An evqa.research output (the research agent). What kind of answer it is follows from its own operation."""
    d = json.loads(path.read_text(encoding="utf-8"))
    n = blank()
    res = d.get("result") or {}
    st, op = d["status"], res.get("op")
    n["abstain"], n["abstain_kind"] = st in ("none", "exhausted", "error"), res.get("reason", st) if st in ("none", "exhausted", "error") else ""
    n["qualified"] = st == "qualified"
    vals, names = list(d.get("values") or []), list(d.get("names") or [])
    if op == "difference" and vals:
        n["change"] = vals[0]
    elif op == "extreme" and names:
        n["winner"], n["winner_value"] = names[0] if len(names) == 1 else None, vals[0] if vals else None
        n["items"] = names if len(names) > 1 else []
    elif op in ("filter", "count"):
        n["items"] = names
    else:
        n["values"], n["items"] = vals, names if d.get("mode") == "free" else []
        if d.get("mode") == "free" and len(names) == 1:
            n["winner"] = names[0]
        if d.get("mode") == "free" and len(vals) == 1:
            n["change"] = vals[0]
    used = res.get("used") or []
    n["used"] = [{"paper": u["paper"], "start": u["start"], "end": u["end"], "value": str(dec(u.get("shown")))} for u in used if u.get("paper")]
    if not n["used"]:
        n["used"] = [{"paper": e["paper"], "start": e["start"], "end": e["end"], "value": v} for e in d.get("evidence") or []
                     for v in ([str(dec(x)) for x in vals] or ["None"]) if e.get("paper")]
    n["considered"] = n["used"] + [{"paper": u["paper"], "start": u["start"], "end": u["end"], "value": str(dec(u.get("shown")))}
                                   for u in res.get("considered") or []]
    t = (d.get("cost") or {}).get("total") or {}
    n.update(calls=t.get("calls", 0), replays=t.get("cache_hits", 0), tokens_in=t.get("prompt_tokens", 0),
             tokens_out=t.get("completion_tokens", 0), seconds=d.get("seconds", 0.0), text=d.get("sentence", ""))
    return n


def from_evqa(qdir: Path) -> dict:
    n = blank()
    if not (qdir / "answer.json").is_file():
        n["present"] = (qdir / "events.jsonl").is_file()
        n["abstain"], n["abstain_kind"], n["text"] = True, "failed", "the run gave no answer file"
    else:
        a = json.loads((qdir / "answer.json").read_text(encoding="utf-8"))
        rows = [json.loads(line) for line in (qdir / "rows.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()] \
            if (qdir / "rows.jsonl").is_file() else []
        n["abstain"], n["abstain_kind"] = bool(a.get("not_reported")), "not_reported" if a.get("not_reported") else ""
        n["text"] = a.get("sentence", "")
        used: list[int] = []
        if a["type"] == "lookup":
            n["values"] = [r["value"] for r in a.get("table") or []]
        elif a["type"] == "best":
            g = (a.get("groups") or [{}])[0]
            n["winner"] = g.get("winner") if g.get("status") == "winner" else None
            n["winner_value"] = (g.get("ranking") or [{}])[0].get("value") if n["winner"] else None
            n["qualified"] = bool(g.get("missing"))
            used += [i for r in g.get("ranking") or [] for i in r.get("rows") or []]
            if g.get("status") != "winner":
                n["items"] = [r.get("candidate") for r in g.get("ranking") or []]
        elif a["type"] == "effect":
            e = (a.get("effects") or [{}])[0]
            n["change"] = e.get("difference")
            used += e.get("rows") or []
        elif a["type"] == "trend":
            n["values"] = [p["value"] for s in a.get("trend") or [] for p in s.get("points") or []]
        elif a["type"] == "list":
            n["items"] = a.get("items") or [p.get("paper") for p in a.get("papers") or []]
        used += [i for r in a.get("table") or [] for i in r.get("rows") or []]
        if not n["abstain"] and not (n["values"] or n["winner"] or n["change"] or n["items"]):
            n["abstain"], n["abstain_kind"] = True, "no_result"
        for i in dict.fromkeys(used):
            if 0 <= i < len(rows) and rows[i].get("quote_start", -1) >= 0:
                r = rows[i]
                value = (r.get("std") or {}).get("value") if isinstance(r.get("std"), dict) else None
                n["used"].append({"paper": r["paper"], "start": r["quote_start"], "end": r["quote_end"],
                                  "value": str(dec(value if value is not None else r.get("raw")))})
        n["considered"] = list(n["used"])
    if (qdir / "find.jsonl").is_file():
        for line in (qdir / "find.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                h = json.loads(line)
                n["regions"] += [[h["paper"], p["start"], p["end"]] for p in h.get("passages") or []]
    if (qdir / "events.jsonl").is_file():
        for line in (qdir / "events.jsonl").read_text(encoding="utf-8").splitlines():
            llm = (json.loads(line).get("data") or {}).get("llm") if line.strip() else None
            if llm:
                n["calls"] += llm.get("calls", 0)
                n["replays"] += llm.get("cache_hits", 0)
                n["tokens_in"] += llm.get("prompt_tokens", 0)
                n["tokens_out"] += llm.get("completion_tokens", 0)
    if (qdir / "wall.json").is_file():
        n["seconds"] = json.loads((qdir / "wall.json").read_text())["seconds"]
    return n


# ------------------------------------------------------------------ judging
def backs(fact: dict, item: dict) -> bool:
    if item["paper"] != fact["paper"]:
        return False
    if not any(p == item["paper"] and item["start"] <= a and b <= item["end"] for p, a, b in fact["spans"]):
        return False
    return dec(item["value"]) == dec(fact["value"]) or fact.get("relative", False)


def region_spans(n: dict, regions: dict) -> list[list]:
    return [r if isinstance(r, list) else regions[r] for r in n["regions"] if isinstance(r, list) or r in regions]


def judge(g: dict, n: dict, regions: dict) -> dict:
    t = g["type"]
    if t == "absent":
        correct = n["abstain"]
    elif n["abstain"]:
        correct = False
    elif t == "lookup":
        correct = {dec(v) for v in n["values"]} == {dec(g["answer"])}
    elif t == "several":
        correct = {dec(v) for v in n["values"]} == {dec(v) for v in g["answer"]}
    elif t == "difference":
        correct = n["change"] is not None and abs(dec(n["change"])) == abs(dec(g["answer"]["change"]))
    elif t in ("best", "rank"):
        correct = bool(n["winner"]) and same_name(g["answer"]["winner"], n["winner"])
    else:
        gold, got = g["answer"], n["items"]
        correct = bool(got) and all(any(same_name(a, b) for b in got) for a in gold) \
            and all(any(same_name(a, b) for a in gold) for b in got)
    evidence = all(any(backs(f, i) for i in n["used"]) for f in g["answer_facts"])
    if t in ("best", "rank") and n["winner_value"] is not None:
        # the winner must be named for the gold number, not for another number that happens to rank the same way
        top = [f for f in g["answer_facts"] if same_name(g["answer"]["winner"], f["subject"])
               or same_name(g["answer"]["winner"], " ".join(str(v) for v in f["setting"].values()))]
        evidence = evidence and any(dec(n["winner_value"]) == dec(f["value"]) for f in top)
    sufficient = all(any(backs(f, i) for i in n["considered"]) for f in g["pool_facts"])
    spans = region_spans(n, regions)
    pool = g["pool_facts"]
    seen = sum(1 for f in pool if any(p == q and a <= s and e <= b for p, s, e in f["spans"] for q, a, b in spans))
    if t == "absent":
        outcome = "fsc" if correct else "wrong"
    elif n["abstain"]:
        outcome = "abstained"
    elif not correct:
        outcome = "wrong"
    else:
        outcome = "fsc" if evidence and sufficient else "correct_unsupported"
    return {"correct": bool(correct), "evidence": evidence, "sufficient": sufficient, "outcome": outcome,
            "qualified": n["qualified"], "unsupported_claim": outcome in ("wrong", "correct_unsupported")
            and not n["qualified"] and not (t == "absent"), "false_value_on_absent": t == "absent" and not correct,
            "recall": [seen, len(pool)], "abstain_kind": n["abstain_kind"], "calls": n["calls"],
            "replays": n["replays"], "tokens_in": n["tokens_in"], "tokens_out": n["tokens_out"],
            "seconds": n["seconds"], "text": n["text"][:400]}


def all_regions() -> dict:
    sys.path.insert(0, str(REPO / "backend"))
    from evqa import corpus
    from evqa.compiler import source
    return {rid: [r.paper, r.start, r.end] for d in source.read_corpus(corpus.papers("webis")).values()
            for rid, r in d.regions.items()}


def systems(root: Path) -> dict[str, tuple]:
    out = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        if d.name == "E":
            out["E evqa"] = (d, from_evqa, True)
        elif d.name.startswith(("N", "F", "S")):
            out[d.name] = (d, from_research, False)
        elif d.name.startswith("A"):
            out[d.name] = (d, from_minimal, False)
        elif d.name.startswith(("B", "L")):
            out[d.name] = (d, from_compiler, False)
    return out


def table(gold: dict, root: Path, regions: dict) -> dict:
    res: dict = {}
    for name, (d, adapt, folder) in systems(root).items():
        for qid, g in gold.items():
            path = d / qid if folder else d / f"{qid}.json"
            if not path.exists():
                continue
            n = adapt(path)
            if n["present"]:
                res.setdefault(name, {})[qid] = judge(g, n, regions)
    return res


def summary(rows: dict) -> dict:
    n = len(rows)
    count = lambda key, val=True: sum(1 for r in rows.values() if r[key] == val)   # noqa: E731
    seen, pool = sum(r["recall"][0] for r in rows.values()), sum(r["recall"][1] for r in rows.values())
    return {"questions": n, "correct": count("correct"), "fsc": count("outcome", "fsc"),
            "correct_unsupported": count("outcome", "correct_unsupported"), "wrong": count("outcome", "wrong"),
            "abstained_with_gold_answer": count("outcome", "abstained"), "unsupported_claims": count("unsupported_claim"),
            "recall": f"{seen}/{pool}", "calls": sum(r["calls"] for r in rows.values()),
            "replays": sum(r["replays"] for r in rows.values()),
            "tokens_in": sum(r["tokens_in"] for r in rows.values()),
            "tokens_out": sum(r["tokens_out"] for r in rows.values()),
            "seconds": round(sum(r["seconds"] for r in rows.values()), 1)}


def markdown(gold: dict, res: dict, title: str) -> str:
    names = list(res)
    short = {"fsc": "FSC", "correct_unsupported": "right, unsupported", "wrong": "WRONG", "abstained": "abstained"}
    out = [f"## {title}", "", "| Q | type | gold | " + " | ".join(names) + " |", "|---|---|---|" + "---|" * len(names)]
    for qid, g in gold.items():
        cells = []
        for s in names:
            r = res[s].get(qid)
            cells.append("-" if r is None else short[r["outcome"]] + (" +q" if r["qualified"] else "")
                         + (f" ({r['abstain_kind']})" if r["abstain_kind"] else ""))
        ans = g["answer"]
        ans = ans.get("winner") or ans.get("change") if isinstance(ans, dict) else ans
        out.append(f"| {qid} | {g['type']} | {json.dumps(ans, ensure_ascii=False)[:60]} | " + " | ".join(cells) + " |")
    keys = ["questions", "fsc", "correct", "correct_unsupported", "wrong", "abstained_with_gold_answer",
            "unsupported_claims", "recall", "calls", "replays", "tokens_in", "tokens_out", "seconds"]
    out += ["", "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    sums = {s: summary(res[s]) for s in names}
    out += [f"| {k} | " + " | ".join(str(sums[s][k]) for s in names) + " |" for k in keys]
    return "\n".join(out) + "\n"


def main() -> None:
    name = sys.argv[1]
    root = ROOT / name
    gold = json.loads((root / "gold.json").read_text(encoding="utf-8"))
    regions = all_regions()
    res = table(gold, root, regions)
    md = markdown(gold, res, f"{name}: every system on its own retrieval")
    out = {"main": res, "summary": {s: summary(r) for s, r in res.items()}}
    adv = root / "adversarial"
    if adv.is_dir():
        ares = table(gold, adv, regions)
        sub = {q: g for q, g in gold.items() if any(q in r for r in ares.values())}
        md += "\n" + markdown(sub, ares, f"{name}: controlled evidence (rows or regions withheld)")
        out["adversarial"] = ares
        out["adversarial_summary"] = {s: summary(r) for s, r in ares.items()}
    (root / "scores.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (root / "scores.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
