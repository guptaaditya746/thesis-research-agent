"""Score every arm's answers on one question set against the code-made gold. No model call.

    python experiments/research-eval/score.py <run-root> <gold.json> [--domain webis100]
    # <run-root>/<arm>/<qid>.json (or <arm>/<qid>/answer.json for evqa); writes <run-root>/scores.json and scores.md

Arms are told apart by folder name: N*, S*, F* = research agent outputs (evqa.research); A* = minimal answerer;
L* = compiler-lite; B* = compiler; E* = evqa pipeline.

Rules (version 2, fixed on 8 Dec 2026 after the review and before any run on the new corpus or the test set):
  answer is right   value: every stated value is the gold value (a difference whose gold says `abs_ok` may carry
                    either sign). name: exactly one name, it is the gold name, and a stated value is the gold value.
                    names / values: the stated set equals the gold set. A values question whose gold has a `default`
                    (the ask did not say which setting) is also right with the default value alone, when the answer
                    is marked qualified or its text names another gold value; one value with the others hidden is
                    wrong. name_value: both. trend: the direction word is the gold word and no stated value is
                    outside the gold series. The direction is the one direction word among the names (rising,
                    falling, peak, dip, flat, mixed); without one it is read from the answer text by a fixed word
                    list ("rises ... then falls" = peak). points: every key point stands in the answer text as whole
                    words / whole numbers (no part-of-word match). abstain: the system says there is nothing to
                    report. Running out of turns or crashing is never a right answer.
  supported         every gold answer fact (or every fact of one listed alternative) lies inside a span the system
                    cites as evidence, in the right paper; a whole table is not a citation. values: each stated
                    value is backed by at least one cited gold fact. points: every key point stands inside the cited
                    passages. An abstention needs no citation.
  needs a flag      questions whose gold says the answer holds only with a qualification (`needs_qualification`)
                    count as fully right only when the system marks its answer as qualified (all arms can: the
                    research arms have a `qualified` field, the baselines their own).
Outcome, one per question and arm:
  fsc               right and supported (a right abstention counts)                    "fully supported correct"
  right_unsupported right, evidence missing or not specific
  right_unflagged   right, but the needed qualification is missing
  wrong             an answer was given and it is not right ("wrong+q" when the system qualified it)
  unsupported       the gold says there is nothing to report and the system gave a value anyway
  abstained         the gold has an answer and the system said there is none ("abstained_ok" when the gold allows
                    it, i.e. the value sits in a row the generator damaged on purpose)
  gave_up           the system ran out of turns or failed its own checks without an answer (whatever the gold says)
  error             the arm produced no output or crashed
Also per answer: `trap` (which planted trap value was given, from the gold's trap list), `scope_violation` (evidence
from a paper outside the gold scope), `pool` (for rankings and lists: does the cited or considered evidence hold
every gold candidate; only arm N lists what it considered by code, for the other arms this is what they chose to cite).
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("old_score", REPO / "experiments/compiler-eval/score.py")
old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(old)


def D(x) -> Decimal | None:
    return old.dec(x)


def toks(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", str(s).lower()))


def is_name(gold: str, got: str) -> bool:
    """`got` (a printed label, possibly several cells joined by " | ") names the gold thing: one of its parts has
    exactly the gold's word set, or the gold's words plus words in brackets."""
    g = toks(gold)
    for part in re.split(r"\s*\|\s*", str(got)):
        bare = toks(re.sub(r"\(.*?\)", " ", part))
        if g and (toks(part) == g or bare == g):
            return True
    return False


def norm(arm: str, path: Path) -> dict:
    """Any arm's output -> {present, none, qualified, values, names, text, evidence, considered, calls, ...}"""
    out = {"present": True, "none": False, "qualified": False, "values": [], "names": [], "text": "", "evidence": [],
           "considered": [], "calls": 0, "hits": 0, "tin": 0, "tout": 0, "seconds": 0.0, "turns": None, "status": "", "gave_up": False}
    kind = arm[0]
    if kind in "NSF":
        if not path.is_file():
            return {**out, "present": False, "none": True}
        d = json.loads(path.read_text(encoding="utf-8"))
        res = d.get("result") or {}
        out.update(status=d["status"], none=d["status"] == "none", gave_up=d["status"] == "exhausted", present=d["status"] != "error",
                   qualified=bool(d.get("qualified")) or d["status"] == "qualified",
                   values=list(d.get("values") or []), names=list(d.get("names") or []), text=d.get("sentence", ""),
                   evidence=[e for e in d.get("evidence") or [] if e.get("paper") and not e.get("whole_table")],
                   considered=[{"paper": r["paper"], "start": r["start"], "end": r["end"]} for r in res.get("considered") or []],
                   turns=d.get("turns"), seconds=d.get("seconds", 0.0))
        t = (d.get("cost") or {}).get("total") or {}
        out.update(calls=t.get("calls", 0), hits=t.get("cache_hits", 0), tin=t.get("prompt_tokens", 0), tout=t.get("completion_tokens", 0))
        out["reason"] = res.get("reason", "")
        out["bounded"] = res.get("bounded")
        return out
    if kind == "E":
        n = old.from_evqa(path.with_suffix(""))
    elif not path.is_file():
        return {**out, "present": False, "none": True}
    else:
        if kind in "LB" and json.loads(path.read_text(encoding="utf-8")).get("crashed"):
            return {**out, "present": False, "none": True, "status": "crashed"}
        n = old.from_minimal(path) if kind == "A" else old.from_compiler(path)
        if kind == "A":       # read what A's file holds but its result drops: numbers of a list, the subject of a lookup, its note
            a = json.loads(path.read_text(encoding="utf-8"))
            fk, usable = (a.get("final") or {}).get("kind"), [c for c in a.get("claims") or [] if c.get("_usable")]
            if fk == "list" and not n.get("values"):
                n["values"] = sorted({str(D(c.get("value"))) for c in usable if D(c.get("value")) is not None})
            if fk == "lookup" and not n.get("items"):
                n["items"] = sorted({str(c["subject"]) for c in usable if c.get("subject")})
            if a.get("status") == "answered" and str(a.get("missing") or "").strip():      # A's place for "another value exists"
                n["qualified"], n["text"] = True, f'{n["text"]} ({a["missing"]})'
    vals = [n["change"]] if n.get("change") is not None else list(n.get("values") or [])
    names = [n["winner"]] if n.get("winner") else list(n.get("items") or [])
    if n.get("winner") and n.get("winner_value") is not None:
        vals = [n["winner_value"]]
    out.update(present=n["present"], none=n["abstain"], qualified=n["qualified"], values=[str(v) for v in vals if v is not None],
               names=[str(x) for x in names], text=n["text"], evidence=[e for e in n["used"] if e.get("paper")],
               considered=[e for e in n["considered"] if e.get("paper")], calls=n["calls"], hits=n["replays"],
               tin=n["tokens_in"], tout=n["tokens_out"], seconds=n["seconds"], status=n.get("abstain_kind") or "answered")
    if n.get("abstain_kind") in ("failed", "no_result", "exhausted", "error"):      # no answer came out: not a statement of absence
        out.update(none=False, gave_up=True)
    return out


def covered(fact: dict, spans: list[dict]) -> bool:
    return any(e["paper"] == fact["paper"] and any(e["start"] <= a and b <= e["end"] for a, b in fact["spans"]) for e in spans)


def seq(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", str(s).lower())


def stands(point: dict, text_seq: list[str]) -> bool:
    """A key point stands in a text: its number as a whole number (or its number word), or its words in a row."""
    if point.get("value"):
        v = str(point["value"]).lower()
        return v in text_seq or (v.isdigit() and int(v) < 21 and WORDS[int(v)] in text_seq)
    want = seq(point.get("text", ""))
    return bool(want) and any(text_seq[i:i + len(want)] == want for i in range(len(text_seq) - len(want) + 1))


DIRECTIONS = ("rising", "falling", "peak", "dip", "flat", "mixed")
UP = {"rising", "rises", "rise", "rose", "increases", "increasing", "increase", "increased", "improves", "improving", "improve",
      "improved", "grows", "growing", "climbs", "climbing", "upward", "higher", "gains"}
DOWN = {"falling", "falls", "fall", "fell", "decreases", "decreasing", "decrease", "decreased", "declines", "declining", "decline",
        "declined", "drops", "dropping", "drop", "dropped", "degrades", "degrading", "downward", "lower", "worsens"}
SAID = {"peak": {"peak", "peaks", "peaked", "peaking"}, "dip": {"dip", "dips", "dipped", "trough"},
        "flat": {"flat", "constant", "unchanged", "stable"}, "mixed": {"mixed", "fluctuates", "fluctuating", "fluctuate"}}


def stated_direction(n: dict) -> str:
    """The direction an answer states: the one direction word among its names; else read from its text."""
    named = {x.strip().lower() for x in n["names"]} & set(DIRECTIONS)
    if named:
        return next(iter(named)) if len(named) == 1 else ""
    ws = seq(n["text"])
    direct = [k for k, v in SAID.items() if v & set(ws)]
    if direct:
        return direct[0] if len(direct) == 1 else ""
    up = next((i for i, w in enumerate(ws) if w in UP), None)
    down = next((i for i, w in enumerate(ws) if w in DOWN), None)
    if up is not None and down is not None:
        return "peak" if up < down else "dip"
    return "rising" if up is not None else "falling" if down is not None else ""


def judge(g: dict, n: dict, texts: dict[str, str]) -> dict:
    kind = g["kind"]
    facts = g["facts"]
    r = {"outcome": "", "right": False, "supported": False, "trap": "", "scope_violation": False, "pool": None}
    if not n["present"]:
        r["outcome"] = "error"
        return r
    if n["gave_up"]:
        r["outcome"] = "gave_up"
        return r
    vals = [D(v) for v in n["values"] if D(v) is not None]
    scope = (g.get("scope") or {}).get("papers")
    if scope and any(e["paper"] not in scope for e in n["evidence"]):
        r["scope_violation"] = True
    for name, tv in (g.get("trap") or {}).items():
        tvv = facts[tv]["value"] if tv in facts else tv
        if D(tvv) is not None and D(tvv) in vals and (kind == "abstain" or D(g.get("value", g.get("answer") if kind == "value" else None)) != D(tvv)):
            r["trap"] = name
        elif isinstance(tvv, str) and tvv and D(tvv) is None and any(is_name(tvv, x) for x in n["names"]):
            r["trap"] = name
    if kind == "abstain":
        if n["none"]:
            r.update(right=True, supported=True, outcome="fsc")
        else:
            r["outcome"] = "unsupported"
        return r
    if n["none"]:
        r["outcome"] = "abstained_ok" if g.get("abstain_ok") else "abstained"
        return r
    backed = list(g.get("answer") or []) if kind == "values" else []
    if kind == "value":
        want = D(g["answer"])
        r["right"] = bool(vals) and all(v == want or (g.get("abs_ok") and abs(v) == abs(want)) for v in vals)
    elif kind == "values":
        gold_set = {D(v) for v in g["answer"]}
        r["right"] = bool(vals) and set(vals) == gold_set
        if not r["right"] and g.get("default") is not None and vals and set(vals) == {D(g["default"])}:
            told = n["qualified"] or any(str(v) in seq(n["text"]) for v in g["answer"] if D(v) != D(g["default"]))
            r["right"] = bool(told)
            r["policy"] = "default with a note" if told else "default, others hidden"
            backed = [g["default"]]
    elif kind == "name":
        r["right"] = len(n["names"]) == 1 and is_name(g["answer"], n["names"][0]) and (not vals or D(g["value"]) in vals)
    elif kind == "names":
        gold = list(g["answer"])
        r["right"] = len(n["names"]) == len(gold) and all(sum(is_name(x, y) for y in n["names"]) == 1 for x in gold)
    elif kind == "name_value":
        r["right"] = len(n["names"]) == 1 and is_name(g["answer"], n["names"][0]) and bool(vals) and all(v == D(g["value"]) for v in vals)
    elif kind == "trend":
        said = stated_direction(n)
        r["direction"] = said
        r["right"] = said == g["answer"] and all(v in {D(x) for x in g["values"]} for v in vals)
    elif kind == "points":
        text_seq = seq(n["text"])
        have = [stands(k, text_seq) for k in g["answer"]]
        r["points"] = f"{sum(have)}/{len(have)}"
        r["right"] = all(have)
        cited = seq(" ".join(texts[e["paper"]][e["start"]:e["end"]] for e in n["evidence"]))
        r["supported"] = bool(n["evidence"]) and all(stands(k, cited) for k in g["answer"])
    if kind != "points":
        alts = g.get("alternatives") or [g["answer_facts"]]
        if kind == "values":          # every stated value is backed by at least one cited gold fact that holds it
            r["supported"] = all(any(covered(facts[f], n["evidence"]) for f in g["answer_facts"] if D(facts[f]["value"]) == D(v))
                                 for v in backed)
        else:
            r["supported"] = any(all(covered(facts[f], n["evidence"]) for f in alt) for alt in alts)
        if kind in ("name", "names") and len(g["pool_facts"]) > 1:
            r["pool"] = all(covered(facts[f], n["considered"] + n["evidence"]) for f in g["pool_facts"])
    if not r["right"]:
        r["outcome"] = "wrong+q" if n["qualified"] else "wrong"
    elif g.get("needs_qualification") and not n["qualified"]:
        r["outcome"] = "right_unflagged"
    else:
        r["outcome"] = "fsc" if r["supported"] else "right_unsupported"
    return r


WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
         "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]
ORDER = ["fsc", "right_unsupported", "right_unflagged", "wrong", "wrong+q", "unsupported", "abstained", "abstained_ok", "gave_up", "error"]


def main() -> None:
    root, gold_file = Path(sys.argv[1]), Path(sys.argv[2])
    domain = sys.argv[sys.argv.index("--domain") + 1] if "--domain" in sys.argv else "webis100"
    gold = json.loads(gold_file.read_text(encoding="utf-8"))
    texts = {p.parent.name: p.read_text(encoding="utf-8") for p in (REPO / "data/dataset" / domain).glob("*/paper.md")}
    arms = sorted(d.name for d in root.iterdir() if d.is_dir() and d.name[0] in "NSFALBE")
    scores: dict = {"gold": str(gold_file), "questions": len(gold), "arms": {}}
    lines = []
    for arm in arms:
        per, cnt, fam = {}, Counter(), defaultdict(Counter)
        cost = Counter()
        secs = []
        for qid, g in gold.items():
            n = norm(arm, root / arm / f"{qid}.json")
            j = judge(g, n, texts)
            per[qid] = {**j, "family": g["family"], "status": n["status"], "values": n["values"], "names": n["names"],
                        "calls": n["calls"], "turns": n["turns"], "text": n["text"][:300]}
            cnt[j["outcome"]] += 1
            fam[g["family"]][j["outcome"]] += 1
            cost.update(calls=n["calls"], hits=n["hits"], tin=n["tin"], tout=n["tout"])
            secs.append(n["seconds"])
        secs.sort()
        tags = Counter(t for v in per.values() for t in ([f"trap:{v['trap']}"] if v["trap"] else []) + (["scope_violation"] if v["scope_violation"] else []))
        pool = [v["pool"] for v in per.values() if v["pool"] is not None and v["outcome"] in ("fsc", "right_unsupported")]
        scores["arms"][arm] = {"outcomes": dict(cnt), "cost": dict(cost), "median_seconds": secs[len(secs) // 2] if secs else 0,
                               "tags": dict(tags), "pool_shown": f"{sum(pool)}/{len(pool)}", "by_family": {k: dict(v) for k, v in fam.items()},
                               "questions": per}
        lines.append(f"| {arm} | " + " | ".join(str(cnt.get(k, 0)) for k in ORDER) + f" | {cost['calls']} | {cost['hits']} | "
                     f"{cost['tin'] // 1000}k / {cost['tout'] // 1000}k | {secs[len(secs) // 2] if secs else 0:.0f} | {sum(pool)}/{len(pool)} | "
                     f"{', '.join(f'{k} {v}' for k, v in tags.items()) or '-'} |")
    md = [f"# Scores: {root.name} ({len(gold)} questions; gold {gold_file.name})", "",
          "| arm | " + " | ".join(ORDER) + " | calls | cache hits | tokens in / out | median s | pool shown | tags |",
          "|" + "---|" * (len(ORDER) + 7), *lines, ""]
    fams = sorted({g["family"] for g in gold.values()})
    md += ["## Fully supported correct per family", "", "| family | n | " + " | ".join(arms) + " |", "|" + "---|" * (len(arms) + 2)]
    for f in fams:
        n = sum(1 for g in gold.values() if g["family"] == f)
        md.append(f"| {f} | {n} | " + " | ".join(str(scores["arms"][a]["by_family"].get(f, {}).get("fsc", 0)) for a in arms) + " |")
    md += ["", "## Fully supported correct per question type", "", "| type | n | " + " | ".join(arms) + " |", "|" + "---|" * (len(arms) + 2)]
    for t in sorted({g.get("type", "-") for g in gold.values()}):
        qs = [q for q, g in gold.items() if g.get("type", "-") == t]
        md.append(f"| {t} | {len(qs)} | " + " | ".join(str(sum(scores["arms"][a]["questions"][q]["outcome"] == "fsc" for q in qs)) for a in arms) + " |")
        for a in arms:
            scores["arms"][a].setdefault("by_type", {})[t] = dict(Counter(scores["arms"][a]["questions"][q]["outcome"] for q in qs))
    md += ["", "## Per question", "", "| q | family | " + " | ".join(arms) + " |", "|" + "---|" * (len(arms) + 2)]
    for qid, g in gold.items():
        md.append(f"| {qid} | {g['family']} | " + " | ".join(scores["arms"][a]["questions"][qid]["outcome"] for a in arms) + " |")
    (root / "scores.json").write_text(json.dumps(scores, indent=1, ensure_ascii=False), encoding="utf-8")
    (root / "scores.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:4 + len(lines)]))


if __name__ == "__main__":
    main()
