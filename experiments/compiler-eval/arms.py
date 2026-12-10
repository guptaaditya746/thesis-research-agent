"""Run the three systems on one question set, each into its own folder under runs/compiler/<set>/.

    cd backend
    export EVQA_LM_CACHE=$PWD/../runs/compiler/llm-cache.jsonl EVQA_MAX_CALLS=6
    uv run python ../experiments/compiler-eval/arms.py compiler fresh        # B: evidence compiler (evqa.compiler)
    uv run python ../experiments/compiler-eval/arms.py minimal fresh own     # A: one answer call + one verify call + code
    uv run python ../experiments/compiler-eval/arms.py minimal fresh same    #    same, on the regions B read
    uv run python ../experiments/compiler-eval/arms.py lite fresh            # L: compiler-lite (one reading call)
    uv run python ../experiments/compiler-eval/arms.py evqa fresh            # E: the existing pipeline, unchanged
    uv run python ../experiments/compiler-eval/arms.py adversarial fresh     # controlled evidence (rows or regions withheld)

A (minimal) reuses the verify prompt and code checks of experiments/evidence-bundles/baseline.py unchanged
(baseline-verify-v1). Its answer prompt is baseline-answer-v1 plus two output forms (minimal-answer-v2, 9 Dec 2026,
format only): "trend" (one claim per step, code names the direction with the research agent's rule) and "describe"
(a claim may hold a fact in words, which code checks is printed in the quote). v1 had no place for a direction or for
a fact that is not a number, so A lost trend and description questions by its output form. Its own retrieval is the same word-overlap ranking the compiler uses, with
the whole question as the query: the 4 best tables and the 6 best paragraphs. "same" gives it exactly the regions the
compiler read for that question, so the evidence is equal and only the answering mechanism differs.

Adversarial conditions (questions whose gold candidate set has two or more table rows):
- full: the tables that hold the gold candidate facts (found by code from the gold spans), whole.
- omit_top / omit_low: the same tables with the row of the gold winner / of the lowest candidate removed.
  A gets the cut text. B-rows is the compiler told to use only the remaining rows (keep_rows): an ablation that
  imitates building evidence from retrieved text. B reads the source table and is not affected by the cut.
- omit_region (candidate facts in two or more tables): the table holding the winner is withheld from both.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = Path(os.environ["EVAL_ROOT"]) if os.environ.get("EVAL_ROOT") else REPO / "runs" / "compiler"
DOMAIN = os.environ.get("EVAL_DOMAIN", "webis")      # another corpus folder under data/dataset (8 Dec: webis100)
POOL = int(os.environ.get("EVAL_POOL", "3"))

from evqa import corpus, lm  # noqa: E402
from evqa.compiler import locate, source  # noqa: E402
from evqa.compiler.calls import Meter  # noqa: E402
from evqa.compiler.pipeline import answer_question  # noqa: E402
from evqa.compiler.spec import Need, Spec  # noqa: E402

_real = os.environ.get("EVQA_LM_CACHE")
os.environ["EVQA_LM_CACHE"] = str(REPO / "runs" / "evidence-exp" / "llm-cache.jsonl")   # baseline.py's import guard
sys.path.insert(0, str(REPO / "experiments" / "evidence-bundles"))
base = importlib.import_module("baseline")       # prompts and checks only; its cache path is never used (lm is loaded)
os.environ["EVQA_LM_CACHE"] = _real or ""
assert str(lm.CACHE_FILE) == _real, "set EVQA_LM_CACHE before starting"

# A's answer prompt: baseline-answer-v1 with two more operations (trend, describe) and their examples; nothing else changed.
A_PROMPT_VERSION = "minimal-answer-v2 / baseline-verify-v1 (9 Dec 2026)"
A_ANSWER_PROMPT = """Task: answer one research question from the numbered passages below. Use only these passages. Reply with one JSON object and nothing else.

Inputs
- question: the question.
- papers: per paper its id, title and abstract. Background only; never cite it.
- passages: each with an id such as "P-x#2", its paper, its section and its text. Tables come with their caption.

Output JSON
{"status": "answered" | "not_reported",
 "operation": "lookup" | "difference" | "max" | "min" | "list" | "trend" | "describe",
 "claims": [{"id": "c1", "subject": "...", "measure": "...", "settings": "...", "value": "...", "passage": "P-x#2", "quote": "..."}],
 "difference": {"from": "c1", "to": "c2"} or null,
 "missing": "..."}

Rules
- A claim is one reported number from one passage (in "describe" also one reported fact in words). subject: what the number is about (a system, a run, a group). measure: what is measured. settings: every condition the passage states for this number (collection, configuration, group, phase, size, depth), taken from the row label, the column header, the caption or the sentence. value: the number exactly as printed, without the spread after "±"; in "describe", a fact that is not a number is given as its words exactly as printed in the quote.
- quote: copy, character for character, the shortest part of the passage that holds the value and its subject: the table row, or the sentence. Do not add or change any character.
- Make a claim only when its subject, measure and every condition the question names match the passage. A number stated under another condition is not a claim.
- If the question names a condition that no passage states for the matching number, give status "not_reported", no claims, and say in missing which condition is absent and which closest number the passages give instead.
- operation: "lookup" for one number; "difference" when the question asks how much a number changes between two conditions (difference.from = the claim of the starting condition, difference.to = the claim of the end condition); "max" or "min" when it asks which one is higher or lower (one claim per candidate); "list" when it asks for every subject that has a result (one claim per subject, with the number that shows the result); "trend" when it asks how a number changes along a series of settings (one claim per step, in the order of the steps, first step first); "describe" when it asks for facts stated in words, such as a method, a tool or a procedure (one claim per asked fact; measure names the fact).
- Do not compute differences, ranks, totals or directions. Code does that from your claims.

Examples (other fields; the form matters, not the topic)
1) question "What yield did variety Kora give on clay soil?"; passage "F-a#1": "**Table 1.** Grain yield (t/ha) by soil.\\n\\n| Variety | clay | sand |\\n| Kora | 6.1 | 4.9 |"
-> {"status":"answered","operation":"lookup","claims":[{"id":"c1","subject":"Kora","measure":"grain yield (t/ha)","settings":"clay soil","value":"6.1","passage":"F-a#1","quote":"| Kora | 6.1 | 4.9 |"}],"difference":null,"missing":""}
2) question "How much does pupils' reading score change from the first to the third term?"; passage "S-b#3": "Reading score was 41.2 in term 1 and 47.0 in term 3."
-> {"status":"answered","operation":"difference","claims":[{"id":"c1","subject":"pupils","measure":"reading score","settings":"term 1","value":"41.2","passage":"S-b#3","quote":"Reading score was 41.2 in term 1"},{"id":"c2","subject":"pupils","measure":"reading score","settings":"term 3","value":"47.0","passage":"S-b#3","quote":"47.0 in term 3"}],"difference":{"from":"c1","to":"c2"},"missing":""}
3) question "What tensile strength did alloy B reach after aging at 200 C?"; passage "M-c#4": "| Alloy | strength (MPa) |\\n| Alloy B (as cast) | 312 |"
-> {"status":"not_reported","operation":"lookup","claims":[],"difference":null,"missing":"no passage gives alloy B after aging at 200 C; the closest is 312 MPa for alloy B as cast"}
4) question "How does the germination rate of seed line Tavo change as the soil gets warmer?"; passage "G-d#2": "**Table 3.** Germination rate (%) of Tavo by soil temperature.\\n\\n| Temperature | rate |\\n| 10 C | 61 |\\n| 20 C | 78 |\\n| 30 C | 70 |"
-> {"status":"answered","operation":"trend","claims":[{"id":"c1","subject":"Tavo","measure":"germination rate (%)","settings":"10 C","value":"61","passage":"G-d#2","quote":"| 10 C | 61 |"},{"id":"c2","subject":"Tavo","measure":"germination rate (%)","settings":"20 C","value":"78","passage":"G-d#2","quote":"| 20 C | 78 |"},{"id":"c3","subject":"Tavo","measure":"germination rate (%)","settings":"30 C","value":"70","passage":"G-d#2","quote":"| 30 C | 70 |"}],"difference":null,"missing":""}
5) question "Which solvent does the coating protocol use, and how long is each sample dried?"; passage "C-e#5": "All coatings are dissolved in ethyl acetate, and each sample is dried for 12 hours."
-> {"status":"answered","operation":"describe","claims":[{"id":"c1","subject":"coating protocol","measure":"solvent","settings":"all coatings","value":"ethyl acetate","passage":"C-e#5","quote":"All coatings are dissolved in ethyl acetate"},{"id":"c2","subject":"coating protocol","measure":"drying time (hours)","settings":"each sample","value":"12","passage":"C-e#5","quote":"each sample is dried for 12 hours"}],"difference":null,"missing":""}

question: {question}

papers:
{papers}

passages:
{passages}
"""


def a_code_checks(claim: dict, op: str | None, by_id: dict[str, dict]) -> list[str]:
    """baseline.code_checks; in "describe" a value that is not a number passes when its words stand in the quote."""
    fails = base.code_checks(claim, by_id, TEXTS)
    value, quote = str(claim.get("value") or ""), str(claim.get("quote") or "")
    if op == "describe" and not base.numbers(value) and value.strip() and \
            base.norm_ws(value).lower() in base.norm_ws(quote).lower():
        fails = [f for f in fails if "is not one number" not in f]
    return fails


def direction(ys: list) -> str:
    """The direction word of a series, the rule of evqa.research.execute (trend)."""
    ups = [b > a for a, b in zip(ys, ys[1:])]
    downs = [b < a for a, b in zip(ys, ys[1:])]
    top, low = ys.index(max(ys)), ys.index(min(ys))
    if all(ups):
        return "rising"
    if all(downs):
        return "falling"
    if not any(ups) and not any(downs):
        return "flat"
    if all(ups[:top]) and all(downs[top:]) and 0 < top < len(ys) - 1:
        return "peak"
    if all(downs[:low]) and all(ups[low:]) and 0 < low < len(ys) - 1:
        return "dip"
    return "mixed"


def a_compute(ans: dict, claims: list[dict]) -> dict:
    """baseline.compute, plus trend (code names the direction) and describe (the facts as stated)."""
    usable = [c for c in claims if c["_usable"]]
    op = ans.get("operation")
    if ans.get("status") == "not_reported" or op not in ("trend", "describe"):
        return base.compute(ans, usable)
    if not usable:
        return {"kind": "unresolved", "text": "unresolved: no claim passed the checks"}
    if op == "trend":
        if len(usable) < len(claims) or len(usable) < 3:
            return {"kind": "unresolved", "text": "unresolved: a trend needs three or more steps and every step must pass the checks",
                    "values": [c["value"] for c in usable]}
        vals = [str(base.numbers(c["value"])[0]) for c in usable]
        word = direction([base.numbers(c["value"])[0] for c in usable])
        return {"kind": "trend", "direction": word, "values": vals,
                "text": f"trend: {word}; values in step order: " + "; ".join(vals)}
    return {"kind": "describe", "facts": [{"measure": c.get("measure"), "value": c.get("value")} for c in usable],
            "text": "describe: " + "; ".join(str(c.get("value")) for c in usable)}

TEXTS = corpus.papers(DOMAIN)
DOCS = source.read_corpus(TEXTS)
INDEX = locate.Index(DOCS)


def questions(name: str) -> list[dict]:
    path = ROOT / name / "questions.jsonl" if (ROOT / name / "questions.jsonl").is_file() else ROOT / f"{name}-questions.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ B: compiler
def run_compiler(q: dict, out: Path, **kw) -> dict:
    if out.is_file():
        return json.loads(out.read_text(encoding="utf-8"))
    res = answer_question(q["qid"], q["question"], INDEX, Meter(f"{out.parent.name}/{q['qid']}"), **kw)
    write(out, res)
    print("B", out.parent.name, q["qid"], res["status"], "|", res["sentence"][:160], "|", res["cost"]["total"].get("calls"),
          f"{res['seconds']}s", flush=True)
    return res


# ------------------------------------------------------------------ A: minimal
def passage(rid: str, drop_rows: set[str] | None = None) -> dict:
    r = INDEX.regions[rid]
    text = TEXTS[r.paper][r.start:r.end]
    if drop_rows:
        gone = [(r.labels[row].start, r.labels[row].end) for row in drop_rows]
        keep, at = [], r.start
        for line in text.split("\n"):
            a, b = at, at + len(line)
            if not any(a <= s and e <= b for s, e in gone):
                keep.append(line)
            at = b + 1
        text = "\n".join(keep)
    return {"id": rid.replace("/", "#"), "region": rid, "paper": r.paper, "section": r.section, "kind": r.kind,
            "start": r.start, "end": r.end, "text": text}


def own_regions(question: str, tables: int = 4, paragraphs: int = 6) -> list[str]:
    ranked = INDEX.rank(Spec(question, "lookup", [Need("q", "condition", question)]))
    t = [rid for rid, _ in ranked if INDEX.regions[rid].kind == "table"][:tables]
    x = [rid for rid, _ in ranked if INDEX.regions[rid].kind == "text"][:paragraphs]
    return t + x


def run_minimal(q: dict, ps: list[dict], out: Path) -> dict:
    """baseline.run_one with the passages given (A's answer prompt, same verify prompt, same checks and arithmetic)."""
    if out.is_file():
        return json.loads(out.read_text(encoding="utf-8"))
    papers = sorted({p["paper"] for p in ps})
    papers_txt = "\n\n".join(f"[{pid}]\n{base.paper_context(TEXTS[pid])}" for pid in papers)
    pass_txt = "\n\n".join(f"<passage id=\"{p['id']}\" paper=\"{p['paper']}\" section=\"{p['section']}\">\n"
                           f"{p['text']}\n</passage>" for p in ps)
    prompt = A_ANSWER_PROMPT.replace("{question}", q["question"]).replace("{papers}", papers_txt) \
        .replace("{passages}", pass_txt)
    label = f"A/{out.parent.name}/{q['qid']}"
    t0 = time.monotonic()
    with lm.counting(label + "/answer") as c_ans:
        ans, raws = base.ask(lm.make_lm(base.MODEL), prompt)
    by_id = {p["id"]: p for p in ps}
    claims = [c for c in ((ans or {}).get("claims") or []) if isinstance(c, dict)]
    for c in claims:
        c["_code_fails"] = a_code_checks(c, (ans or {}).get("operation"), by_id)
    verdicts, c_ver = {}, {}
    if claims:
        shown = []
        for c in claims:
            p = by_id.get(str(c.get("passage", "")))
            title = base.paper_context(TEXTS[p["paper"]]).splitlines()[0] if p else ""
            shown.append({"id": c.get("id"), "subject": c.get("subject"), "measure": c.get("measure"),
                          "settings": c.get("settings"), "value": c.get("value"),
                          "passage": {"paper_title": title, "text": p["text"]} if p else "(no such passage)"})
        with lm.counting(label + "/verify") as cv:
            ver, _ = base.ask(lm.make_lm(base.MODEL), base.VERIFY_PROMPT.replace(
                "{claims}", json.dumps(shown, ensure_ascii=False, indent=1)))
        c_ver = dict(cv)
        verdicts = {str(v.get("id")): v for v in (ver or {}).get("verdicts") or [] if isinstance(v, dict)}
    for c in claims:
        v = verdicts.get(str(c.get("id")), {})
        c["_verdict"], c["_verdict_reason"] = v.get("verdict", "missing"), v.get("reason", "")
        c["_usable"] = not c["_code_fails"] and c["_verdict"] == "supported"
        c["_paper"] = (by_id.get(str(c.get("passage", ""))) or {}).get("paper")
    final = a_compute(ans or {"status": "answered"}, claims) if ans is not None else \
        {"kind": "unresolved", "text": "unresolved: the answer call gave no JSON"}
    res = {"qid": q["qid"], "question": q["question"], "regions": [p["region"] for p in ps],
           "prompt_chars": len(prompt), "prompt_version": A_PROMPT_VERSION,
           "status": (ans or {}).get("status"), "operation": (ans or {}).get("operation"),
           "missing": (ans or {}).get("missing"), "claims": claims, "final": final,
           "llm": {"answer": dict(c_ans), "verify": c_ver}, "seconds": round(time.monotonic() - t0, 1)}
    write(out, res)
    print("A", out.parent.name, q["qid"], json.dumps(final)[:200], f"{res['seconds']}s", flush=True)
    return res


# ------------------------------------------------------------------ E: existing evqa
def run_evqa(q: dict, qdir: Path) -> None:
    from evqa.contracts import RunConfig
    from evqa.run import Events, run_question
    if (qdir / "answer.json").is_file():
        return
    cfg = RunConfig.model_validate({
        "name": "compiler-eval", "domain": DOMAIN, "mode": "benchmark", "split": "practice", "questions": [],
        "llm": {"backend": "claude", "model": "claude-haiku-5-5", "think": False}, "steps": {},
        "find": {"search_terms": True, "screen_max_papers": 20, "agent_max_steps": 6, "agent": True},
        "closed_book": False})
    qdir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    ok = run_question({"qid": q["qid"], "question": q["question"]}, cfg, qdir, Events(qdir / "events.jsonl"))
    write(qdir / "wall.json", {"qid": q["qid"], "ok": ok, "seconds": round(time.monotonic() - t0, 1)})
    print("E", q["qid"], ok, f"{time.monotonic() - t0:.0f}s", flush=True)


# ------------------------------------------------------------------ adversarial evidence
def gold_tables(g: dict) -> dict[str, dict[str, list[str]]]:
    """{table id: {row id: [gold fact ids]}} for the gold candidate facts printed in tables."""
    out: dict[str, dict[str, list[str]]] = {}
    for f in g["pool_facts"]:
        for paper, a, b in f["spans"]:
            for t in DOCS[paper].tables():
                for (row, _), v in t.cells.items():
                    if v.part.start <= a and b <= v.part.end:
                        out.setdefault(t.id, {}).setdefault(row, [])
                        if f["fact"] not in out[t.id][row]:
                            out[t.id][row].append(f["fact"])
    return out


def adversarial(name: str) -> None:
    gold = json.loads((ROOT / name / "gold.json").read_text(encoding="utf-8"))
    for q in questions(name):
        g = gold[q["qid"]]
        tabs = gold_tables(g)
        rows = [(t, r, fs) for t, rs in tabs.items() for r, fs in rs.items()]
        if g["type"] not in ("rank", "list", "best", "several") or len(rows) < 2:
            continue
        value = {f["fact"]: float(f["value"]) for f in g["pool_facts"]}
        top = {f["fact"] for f in g["answer_facts"][-1:]} if g["type"] in ("rank",) else \
            {max(value, key=value.get)}
        low = {min(value, key=value.get)}
        base_dir = ROOT / name / "adversarial"
        conds: dict[str, dict] = {"full": {"given": sorted(tabs), "drop": {}}}
        for cname, target in (("omit_top", top), ("omit_low", low)):
            drop = {t: {r for r, fs in rs.items() if set(fs) & target} for t, rs in tabs.items()}
            drop = {t: rs for t, rs in drop.items() if rs}
            if drop:
                conds[cname] = {"given": sorted(tabs), "drop": drop}
        top_tables = {t for t, rs in tabs.items() for fs in rs.values() if set(fs) & top}
        if len(tabs) > 1 and len(top_tables) < len(tabs):
            conds["omit_region"] = {"given": sorted(set(tabs) - top_tables), "drop": {}}
        write(base_dir / "conditions" / f"{q['qid']}.json", {k: {"given": v["given"], "drop": {t: sorted(r) for t, r in v["drop"].items()}}
                                                             for k, v in conds.items()})
        for cname, c in conds.items():
            ps = [passage(rid, c["drop"].get(rid)) for rid in c["given"]]
            run_minimal(q, ps, base_dir / f"A-{cname}" / f"{q['qid']}.json")
            closed = cname != "omit_region"
            if cname in ("full", "omit_region"):
                run_compiler(q, base_dir / f"B-{cname}" / f"{q['qid']}.json", given=c["given"], closed=closed)
            else:
                # B reads the source, so the cut cannot reach it: its result is the "full" one (same calls).
                keep = {t: set(INDEX.regions[t].rows) - rs for t, rs in c["drop"].items()}
                run_compiler(q, base_dir / f"Brows-{cname}" / f"{q['qid']}.json", given=c["given"], keep_rows=keep,
                             closed=True)


def main() -> None:
    what, name = sys.argv[1], sys.argv[2]
    qs = questions(name)
    only = [a for a in sys.argv[3:] if a not in ("own", "same")]
    qs = [q for q in qs if not only or q["qid"] in only]
    if what == "compiler":
        with ThreadPoolExecutor(POOL) as pool:
            list(pool.map(lambda q: run_compiler(q, ROOT / name / "B" / f"{q['qid']}.json"), qs))
    elif what == "minimal":
        mode = "same" if "same" in sys.argv[3:] else "own"
        def one(q: dict) -> None:
            if mode == "own":
                rids = own_regions(q["question"])
            else:
                b = json.loads((ROOT / name / "B" / f"{q['qid']}.json").read_text(encoding="utf-8"))
                rids = list(b["bound"]) or own_regions(q["question"])
            run_minimal(q, [passage(r) for r in rids], ROOT / name / f"A-{mode}" / f"{q['qid']}.json")
        with ThreadPoolExecutor(POOL) as pool:
            list(pool.map(one, qs))
    elif what == "lite":
        from evqa.compiler.lite import answer_lite

        def lite(q: dict) -> None:
            out = ROOT / name / "L" / f"{q['qid']}.json"
            if out.is_file():
                return
            meter = Meter(f"L/{q['qid']}")
            try:
                res = answer_lite(q["qid"], q["question"], INDEX, meter)
            except Exception as e:  # noqa: BLE001 - one crash must not end the run (8 Dec: tables with uneven rows)
                res = {"qid": q["qid"], "question": q["question"], "status": "not_established", "crashed": f"{type(e).__name__}: {e}",
                       "answer": {}, "sentence": f"crashed: {type(e).__name__}: {e}", "used": [], "considered": [], "bound": {},
                       "cost": meter.totals(), "seconds": 0.0}
                res["cost"].setdefault("total", {})
            write(out, res)
            print("L", q["qid"], res["status"], "|", res["sentence"][:200], "|", res["cost"]["total"].get("calls"),
                  f"{res['seconds']}s", flush=True)
        with ThreadPoolExecutor(POOL) as pool:
            list(pool.map(lite, qs))
    elif what == "evqa":
        with ThreadPoolExecutor(POOL) as pool:
            list(pool.map(lambda q: run_evqa(q, ROOT / name / "E" / q["qid"]), qs))
    elif what == "adversarial":
        adversarial(name)


if __name__ == "__main__":
    main()
