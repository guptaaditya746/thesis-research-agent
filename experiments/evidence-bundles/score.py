"""Score the 4 runs per fresh question (evqa / baseline x retrieved / curated) against gold.json, after all runs.

    python experiments/evidence-bundles/score.py      # writes runs/evidence-exp/scores.json and prints a table

Gold is read here only. Per run:
- stated: the values (or names) the final answer states as the answer, with the evidence each rests on.
- correct: the stated answer equals the gold (lookup value; effect: the change from -> to; best: the winner; list:
  the same set; absent: "not reported"/unresolved and no value given as the answer).
- supported: correct, and every stated value is anchored (its quote is in paper.md and holds the value) and
  verified (evqa: the row's quote_ok and its question cells accepted by Link; baseline: code checks + verifier
  "supported").
- unsupported: stated values that are not anchored+verified, or that do not belong to the asked settings
  (checked against facts.jsonl: a stated value must equal a gold row's value).
- unresolved: the answer says not reported / could not determine / unresolved. Split into correct (gold absent)
  and incorrect (gold has an answer).
- calls, tokens, cache hits, seconds: evqa from its events.jsonl (steps after Find) plus the shared spec/find
  (prep.json, reported separately); baseline from result.json.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "runs" / "evidence-exp"
GOLD = json.loads((OUT / "gold" / "gold.json").read_text())
CONDS = ("retrieved", "curated")
FACTS = [json.loads(x) for x in (REPO / "data/seed/webis/facts.jsonl").read_text().splitlines() if x.strip()]


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.is_file() else []


def dec(s) -> Decimal | None:
    try:
        return Decimal(str(s))
    except Exception:   # noqa: BLE001
        return None


KEYS = ("requests", "calls", "cache_hits", "prompt_tokens", "completion_tokens")


def _step_llm(d: Path) -> dict[str, dict]:
    return {e["step"]: {**(e["data"].get("llm") or {}), "seconds": e["data"].get("seconds")}
            for e in jl(d / "events.jsonl") if e["kind"] == "end" and e["step"] not in ("spec", "find")}


def evqa_counts(d: Path) -> dict:
    """Per-step counts from events.jsonl. evqa.lm.counting keeps one Counter per label "<qid>/<step>" for the whole
    process, and run_evqa.py ran retrieved then curated in one process, so the curated events hold retrieved +
    curated: the retrieved counts are subtracted here."""
    per = _step_llm(d)
    if d.name == "curated":
        before = _step_llm(d.parent / "retrieved")
        per = {s: {**{k: int(v.get(k, 0)) - int(before.get(s, {}).get(k, 0)) for k in KEYS},
                   "seconds": v.get("seconds")} for s, v in per.items()}
    tot = {k: sum(int(v.get(k, 0)) for v in per.values()) for k in KEYS}
    return {"total": tot, "steps": per}


def evqa_view(qid: str, cond: str) -> dict:
    d = OUT / "evqa" / qid / cond
    if not (d / "answer.json").is_file():
        problems = [e["data"].get("error") for e in jl(d / "events.jsonl") if e["kind"] == "problem"]
        return {"missing": True, "problems": problems}
    ans = json.loads((d / "answer.json").read_text())
    rows = jl(d / "rows.jsonl")
    links = jl(d / "links.jsonl")

    def row_info(i: int) -> dict:
        r = rows[i]
        return {"paper": r["paper"], "subject": r["subject"], "value": (r.get("std") or {}).get("value"),
                "quote": r.get("quote", "")[:90], "quote_ok": r.get("quote_ok"),
                "cells": {s["dimension"]: s["value"] for s in (r.get("setting_set") or {}).get("settings", [])}}
    used: list[int] = []
    stated: list[dict] = []
    t = ans["type"]
    if t == "best":
        for g in ans.get("groups", []):
            for rk in g.get("ranking", []):
                stated.append({"subject": rk["candidate"], "value": rk["value"], "rows": rk.get("rows", [])})
                used += rk.get("rows", [])
    elif t == "trend":
        for s in ans.get("trend", []):
            for p in s.get("points", []):
                stated.append({"at": p.get("at"), "value": p.get("value"), "rows": p.get("rows", []),
                               "group": s.get("group")})
                used += p.get("rows", [])
    elif t == "effect":
        for e in ans.get("effects", []):
            stated.append({"a": e["a"], "b": e["b"], "a_value": e.get("a_value"), "b_value": e.get("b_value"),
                           "difference": e["difference"], "rows": e.get("rows", [])})
            used += e.get("rows", [])
    elif t == "list":
        for it in ans.get("items", []):
            stated.append({"subject": it})
        for p in ans.get("papers", []):
            used += p.get("rows", [])
    else:
        for r in ans.get("table", []):
            stated.append({"value": r["value"], "cells": r["cells"], "rows": r.get("rows", [])})
            used += r.get("rows", [])
    used = sorted(set(used))
    return {"type": t, "sentence": ans.get("sentence", ""), "not_reported": ans.get("not_reported", False),
            "stated": stated, "used_rows": {i: row_info(i) for i in used},
            "cant_tell": ans.get("cant_tell", []), "conflicts": ans.get("conflicts", []),
            "items": ans.get("items", []), "n_rows": len(rows), "n_kept_rows": sum(not r.get("dropped") for r in rows),
            "links": [{"verdict": lk.get("verdict"), "by": lk.get("by"), "note": lk.get("note", "")[:120]}
                      for lk in links],
            "counts": evqa_counts(d), "wall": json.loads((d / "wall.json").read_text()) if (d / "wall.json").is_file()
            else {}}


def base_view(qid: str, cond: str) -> dict:
    p = OUT / "baseline" / qid / cond / "result.json"
    if not p.is_file():
        return {"missing": True}
    r = json.loads(p.read_text())
    claims = [{"id": c.get("id"), "subject": c.get("subject"), "settings": c.get("settings"), "value": c.get("value"),
               "passage": c.get("passage"), "code_fails": c.get("_code_fails"), "verdict": c.get("_verdict"),
               "usable": c.get("_usable")} for c in r["claims"]]
    llm = {"requests": 0, "calls": 0, "cache_hits": 0, "prompt_tokens": 0, "completion_tokens": 0}
    for part in r["llm"].values():
        for k in llm:
            llm[k] += int(part.get(k, 0))
    return {"status": r["status"], "operation": r["operation"], "final": r["final"], "claims": claims,
            "missing_text": r.get("missing"), "counts": {"total": llm, "steps": r["llm"]}, "seconds": r["seconds"]}


def gold_values(g: dict) -> set[Decimal]:
    return {Decimal(r["value"]) for r in g["rows"]}


def judge_evqa(qid: str, v: dict) -> dict:
    g = GOLD[qid]
    if v.get("missing"):
        return {"correct": False, "supported": False, "unresolved": "failed run", "unsupported": 0, "why": "no answer"}
    used = v["used_rows"]
    anchored = all(u["quote_ok"] for u in used.values())
    gv = gold_values(g)
    vals = [dec(u["value"]) for u in used.values()]
    if g["type"] == "effect":     # the other points of the asked series (same subject, measure, dataset) are real
        gv = gv | {Decimal(str(f["value"])) for f in FACTS if f.get("kind") == "result"
                   and f.get("paper") in {r["paper"] for r in g["rows"]} and f.get("measure") == g["filter"]["measure"]
                   and f.get("dataset") == g["filter"]["dataset"]}
    unsupported = sum(1 for u, x in zip(used.values(), vals, strict=True) if not u["quote_ok"] or x not in gv)
    empty = not v["stated"] or v["not_reported"]
    out = {"unsupported": unsupported, "anchored": anchored}
    t = g["type"]
    if t == "absent":
        ok = empty
        out.update(correct=ok, unresolved="correct" if ok else None,
                   why="not reported" if ok else f"stated {v['stated']}")
    elif empty:
        out.update(correct=False, unresolved="incorrect", why="not reported / nothing fits")
    elif t == "lookup":
        got = {dec(s["value"]) for s in v["stated"]}
        ok = got == {dec(g["answer"])}
        out.update(correct=ok, why=f"stated {sorted(map(str, got))}")
    elif t == "effect":
        a = g["answer"]
        pts = {}
        for s in v["stated"]:
            if "at" in s:
                pts[str(s["at"])] = dec(s["value"])
        if v["type"] == "effect":
            diffs = [dec(s["difference"]) for s in v["stated"]]
            ok = dec(a["change"]) in diffs or -dec(a["change"]) in diffs
            out.update(correct=ok, why=f"effect differences {diffs}")
        else:
            import re
            at = {int(m.group()): x for k, x in pts.items() if (m := re.search(r"\d+", k.replace(",", "")))}
            lo, hi = at.get(1000), at.get(50000)
            ends = lo == dec(a["from"]) and hi == dec(a["to"])
            out.update(correct=False, partial=ends,
                       why=f"{v['type']} answer, points {{{', '.join(f'{k}: {x}' for k, x in pts.items())}}}; "
                           f"endpoints right: {ends}; the change itself is not computed")
    elif t == "best":
        winners = [s["subject"] for s in v["stated"][:1]]
        ok = winners == [g["answer"]["winner"]]
        out.update(correct=ok, why=f"ranking {[(s['subject'], s['value']) for s in v['stated']]}")
    elif t == "list":
        got = set(v["items"]) or {s.get("subject") for s in v["stated"]}
        want = set(g["answer"])
        ok = got == want
        out.update(correct=ok, why=f"items {sorted(got)}; missing {sorted(want - got)}; extra {sorted(got - want)}",
                   extra=len(got - want), missing=len(want - got))
        out["unsupported"] = len(got - want)
    out["supported"] = bool(out.get("correct")) and anchored and (t == "absent" or out["unsupported"] == 0)
    return out


def judge_base(qid: str, v: dict) -> dict:
    g = GOLD[qid]
    if v.get("missing"):
        return {"correct": False, "supported": False, "unresolved": "failed run", "unsupported": 0, "why": "no result"}
    f = v["final"]
    used = [c for c in v["claims"] if c["usable"]]
    gv = gold_values(g)
    unsupported = sum(1 for c in used if dec(c["value"]) not in gv) if g["type"] != "list" else 0
    rejected = sum(1 for c in v["claims"] if not c["usable"])
    out = {"rejected_claims": rejected, "unsupported": unsupported, "anchored": True}
    t = g["type"]
    if t == "absent":
        ok = f["kind"] in ("not_reported", "unresolved")
        out.update(correct=ok, unresolved="correct" if ok else None, why=f["text"][:160])
    elif f["kind"] in ("not_reported", "unresolved"):
        out.update(correct=False, unresolved="incorrect", why=f["text"][:160])
    elif t == "lookup":
        ok = f["kind"] == "lookup" and dec(f["value"]) == dec(g["answer"])
        out.update(correct=ok, why=f["text"])
    elif t == "effect":
        ok = f["kind"] == "difference" and dec(f["change"]) == dec(g["answer"]["change"]) \
            and dec(f["from"]) == dec(g["answer"]["from"])
        out.update(correct=ok, why=f["text"])
    elif t == "best":
        ok = f.get("winner", "").lower() == g["answer"]["winner"].lower()
        out.update(correct=ok, why=f["text"])
    elif t == "list":
        got = {x.split(" (")[0].strip() for x in f.get("items", [])}
        want = set(g["answer"])
        ok = got == want
        out.update(correct=ok, why=f"items {sorted(got)}; missing {sorted(want - got)}; extra {sorted(got - want)}",
                   extra=len(got - want), missing=len(want - got))
        out["unsupported"] = len(got - want)
    out["supported"] = bool(out.get("correct")) and out["unsupported"] == 0
    return out


def main() -> None:
    res = {}
    for qid in GOLD:
        res[qid] = {}
        for cond in CONDS:
            ev, bv = evqa_view(qid, cond), base_view(qid, cond)
            res[qid][f"evqa/{cond}"] = {"view": ev, "judge": judge_evqa(qid, ev)}
            res[qid][f"baseline/{cond}"] = {"view": bv, "judge": judge_base(qid, bv)}
    prep = {qid: json.loads((OUT / "evqa" / qid / "shared" / "prep.json").read_text()) for qid in GOLD
            if (OUT / "evqa" / qid / "shared" / "prep.json").is_file()}
    (OUT / "scores.json").write_text(json.dumps({"runs": res, "prep": prep}, indent=1, default=str) + "\n")
    print("| q | run | correct | supported | unresolved | unsupported | calls (real/req) | tokens in/out | s | why |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for qid, runs in res.items():
        for name, r in runs.items():
            j, v = r["judge"], r["view"]
            c = (v.get("counts") or {}).get("total", {})
            secs = (v.get("wall") or {}).get("seconds") if name.startswith("evqa") else (v.get("seconds") or {}).get("total")
            print(f"| {qid} | {name} | {j.get('correct')}{' (partial)' if j.get('partial') else ''} | "
                  f"{j.get('supported')} | {j.get('unresolved') or '-'} | {j.get('unsupported')} | "
                  f"{c.get('calls')}/{c.get('requests')} | {c.get('prompt_tokens')}/{c.get('completion_tokens')} | "
                  f"{secs} | {str(j.get('why'))[:150]} |")


if __name__ == "__main__":
    main()
