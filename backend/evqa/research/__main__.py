"""System N (index-free, protocol-guided) from the terminal.

    cd backend
    # one question, autonomous
    uv run --no-sync python -m evqa.research ask --docs ROOT --question "..." --out OUT
    # one question, protocol written with you in the terminal (saved; reuse it with --protocol-file)
    uv run --no-sync python -m evqa.research ask --docs ROOT --question "..." --mode human --out OUT
    # a question file ({"qid", "question"} per line): autonomous, LLM-authored protocol, or sim-junior (a model
    # playing a junior researcher in the protocol dialogue; a stress test, not a human study)
    uv run --no-sync python -m evqa.research batch --docs ROOT --questions-file Q.jsonl --mode llm-protocol --out OUT

ROOT holds one folder per document with a paper.md. Writes OUT/<qid>.json (raw run: answer, evidence ledger, trace,
protocol, resources) and OUT/<qid>.record.json (eval-record-v1). Human mode ends with 4 feedback questions
(OUT/<qid>.feedback.json, saved after each reply); give or redo them later with
    uv run --no-sync python -m evqa.research feedback --out OUT --qid q1 Model: claude-haiku-5-5 via evqa.lm.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from evqa.compiler.calls import Meter
from evqa.research import protocol as PR
from evqa.research.simulated import junior_interview
from evqa.research.engine import Budget, cost_usd, run
from evqa.research.record import eval_record

MODEL = "claude-haiku-5-5"


def one(qid: str, question: str, a: argparse.Namespace, out: Path) -> dict[str, Any]:
    dest = out / f"{qid}.json"
    if dest.exists() and not a.force:
        done = json.loads(dest.read_text(encoding="utf-8"))
        if done.get("termination") not in ("failed", "tool_error"):
            return done
    p, plog, pcost = None, None, None
    if a.protocol_file:
        d = json.loads(Path(a.protocol_file).read_text(encoding="utf-8"))
        p = PR.freeze(d, question, d.get("authoring", "human"))
    elif a.mode in ("llm-protocol", "human", "sim-junior"):
        pm = Meter(f"protocol/{qid}")
        if a.mode == "llm-protocol":
            p = PR.freeze(PR.author(question, a.guidance, pm, ask_clarifications=False), question, "llm")
        else:
            p, plog = junior_interview(question, pm) if a.mode == "sim-junior" else PR.interview(question, pm, guidance=a.guidance)
            if p is not None:
                (out / f"{qid}.protocol.json").write_text(json.dumps(p.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
        pcost = pm.totals()
        pcost["cost_usd"] = cost_usd(pcost["total"])
    budget = Budget(llm_calls=a.turns)
    m = Meter(f"research/{qid}")
    raw = run(qid, question, Path(a.docs), m, protocol=p, autonomous=p is None, budget=budget,
              config=None if p or a.mode == "autonomous" else "autonomous (researcher chose it)")
    raw["protocol_stage"] = {"cost": pcost, "interaction": plog}
    dest.write_text(json.dumps(raw, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    rec = eval_record(raw, system_id="evqa-N2", run_id=out.name, model=MODEL)
    rec["ext"]["protocol_cost"] = pcost
    (out / f"{qid}.record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    ans = raw["answer"] or {}
    print(f"done {qid} {raw['termination']} {ans.get('status')} :: {str(ans.get('answer'))[:160]}", flush=True)
    if a.mode == "human" and raw.get("protocol"):
        feedback(raw, save=saver(out / f"{qid}.feedback.json"))
    return raw


def saver(path: Path):
    return lambda fb: path.write_text(json.dumps(fb, ensure_ascii=False, indent=1), encoding="utf-8")


def show_answer(raw: dict[str, Any]) -> str:
    """The answer with every claim and the exact source text it cites (for the researcher to judge)."""
    ans = raw["answer"]
    if not ans:
        return f"No accepted answer (termination: {raw['termination']})."
    ev = {e["evidence_id"]: e for e in raw["evidence"]}
    docs = raw["documents"]
    lines = [f"ANSWER ({ans['status']}" + (f", verdict {ans['verdict']}" if ans.get("verdict") else "") + f"):\n{ans['answer']}", "", "CLAIMS AND SOURCES:"]
    for c in ans.get("claims", []):
        lines.append(f"- [{c['type']}] {c['text']}")
        for i in c.get("evidence_ids", []):
            e = ev.get(i)
            if e:
                lines.append(f"    {i} {docs[e['alias']]['id']} lines {e['start_line']}-{e['end_line']}: {e['text'][:300]}")
    if ans.get("unresolved"):
        lines += ["", "UNRESOLVED:"] + [f"- {u}" for u in ans["unresolved"]]
    if ans.get("protocol_status"):
        lines += ["", "PROTOCOL: " + ", ".join(f"{k} {v}" for k, v in ans["protocol_status"].items())]
    return "\n".join(lines)


BAD = object()  # a reply that is not one of the options: ask again


def feedback(raw: dict[str, Any], read=input, show=print, save=None) -> dict[str, Any]:
    """Researcher feedback after a protocol-guided run (spec: observe the answer and evidence, record feedback).
    Saved after every reply, so a lost terminal keeps what was answered (`complete` false); give the rest later
    with the `feedback` subcommand."""
    show("\n" + show_answer(raw) + "\n")
    fb: dict[str, Any] = {"qid": raw["qid"], "protocol_id": (raw.get("protocol") or {}).get("protocol_id"),
                          "usefulness_1_5": None, "scope_right": None, "sources_support": None, "note": None,
                          "complete": False, "recorded_at": None}
    steps = [("usefulness_1_5", "How useful is this answer for your question? 1 (not) - 5 (very): ",
              lambda x: int(x) if x.isdigit() and 1 <= int(x) <= 5 else BAD),
             ("scope_right", "Did the investigation cover what you meant (scope right)? [y/n]: ",
              lambda x: {"y": True, "n": False}.get(x.lower()[:1], BAD)),
             ("sources_support", "Do the cited sources support the claims, as far as you can see? [y/n/unsure]: ",
              lambda x: {"y": "yes", "n": "no", "u": "unsure"}.get(x.lower()[:1], BAD)),
             ("note", "Anything to change in the protocol or the answer (free text, empty to skip): ", lambda x: x)]
    try:
        for key, q, parse in steps:
            while (v := parse(read(q).strip())) is BAD:
                show("please answer with one of the options shown")
            fb[key] = v
            fb["recorded_at"] = __import__("time").time()
            if save:
                save(fb)
        fb["complete"] = True
    except (EOFError, KeyboardInterrupt):
        show("\nfeedback stopped; what was answered is saved")
    if save:
        save(fb)
    return fb


def main() -> int:
    ap = argparse.ArgumentParser(prog="evqa.research")
    sub = ap.add_subparsers(dest="cmd", required=True)
    fp = sub.add_parser("feedback", help="give (or redo) researcher feedback on a saved run")
    fp.add_argument("--out", required=True)
    fp.add_argument("--qid", default="q1")
    for name in ("ask", "batch"):
        s = sub.add_parser(name)
        s.add_argument("--docs", required=True, help="corpus root: one folder per document with paper.md")
        s.add_argument("--out", required=True)
        s.add_argument("--mode", default="autonomous", choices=["autonomous", "llm-protocol", "sim-junior"] + (["human"] if name == "ask" else []))
        s.add_argument("--guidance", default="", help="researcher guidance for the protocol author")
        s.add_argument("--protocol-file", default="", help="reuse a saved protocol (same guidance across runs)")
        s.add_argument("--turns", type=int, default=24, help="model turns (answer reserve included)")
        s.add_argument("--force", action="store_true", help="run again even if OUT/<qid>.json exists")
        if name == "ask":
            s.add_argument("--question", required=True)
            s.add_argument("--qid", default="q1")
        else:
            s.add_argument("--questions-file", required=True)
            s.add_argument("--qids", default="")
            s.add_argument("--parallel", type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    if a.cmd == "feedback":
        raw = json.loads((out / f"{a.qid}.json").read_text(encoding="utf-8"))
        feedback(raw, save=saver(out / f"{a.qid}.feedback.json"))
        return 0
    out.mkdir(parents=True, exist_ok=True)
    if a.cmd == "ask":
        one(a.qid, a.question, a, out)
        return 0
    qs = [json.loads(x) for x in Path(a.questions_file).read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.qids:
        qs = [q for q in qs if q["qid"] in a.qids.split(",")]
    with ThreadPoolExecutor(max_workers=a.parallel) as pool:
        rs = list(pool.map(lambda q: one(q["qid"], q["question"], a, out), qs))
    (out / "summary.json").write_text(json.dumps([{"qid": r["qid"], "termination": r["termination"],
                                                   "status": (r["answer"] or {}).get("status"),
                                                   "answer": (r["answer"] or {}).get("answer")} for r in rs],
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print("done all", len(rs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
