#!/usr/bin/env python3
"""Report on System N pilot runs (no model calls).

Usage: python mode_report.py NAME=RUNDIR ... [--json OUT]
Prints a markdown summary table (one row per run, over the questions common
to all runs) and a per-question status/claim_coverage table.
Scores are averaged over scorable questions that have a score entry.
"""
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path


def load_run(d):
    d = Path(d)
    ans = {}
    for f in sorted((d / "answers").glob("*.json")):
        if f.name.count(".") != 1 or f.stem == "summary":
            continue  # skip .protocol.json, .record.json, summary.json
        try:
            j = json.loads(f.read_text())
        except Exception:
            continue
        if isinstance(j, dict) and "answer" in j:
            ans[f.stem] = j
    scores = {}
    for f in sorted((d / "scores").glob("H*.N.json")) if (d / "scores").is_dir() else []:
        try:
            qs = json.loads(f.read_text()).get("questions", {})
        except Exception:
            continue
        for q, v in qs.items():
            scores[f"{f.name.split('.')[0]}_{q}"] = v
    return ans, scores


def agent_tokens(r):
    i, o = r.get("input_tokens"), r.get("output_tokens")
    if i is not None and o is not None and (i or o):
        return i + o
    return r.get("tokens_estimated") or 0


def proto_tokens(j):
    t = ((j.get("protocol_stage") or {}).get("cost") or {}).get("total") or {}
    return (t.get("prompt_tokens") or 0) + (t.get("completion_tokens") or 0)


def med(xs):
    return st.median(xs) if xs else None


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def summarize(ans, scores, qids):
    A = [ans[q] for q in qids]
    s = {"n": len(A)}
    s["terminations"] = dict(Counter(a.get("termination") for a in A))
    s["status"] = {k: sum(1 for a in A if a["answer"].get("status") == k)
                   for k in ("answered", "partial", "abstained")}
    s["verdict_non_null"] = sum(1 for a in A if a["answer"].get("verdict") is not None)
    claims = [a["answer"].get("claims") or [] for a in A]
    s["mean_claims"] = mean([len(c) for c in claims])
    allc = [c for cs in claims for c in cs]
    s["claim_type_share"] = {t: (sum(1 for c in allc if c.get("type") == t) / len(allc) if allc else None)
                             for t in ("reported", "derived", "inferred")}
    P = [a.get("protocol") for a in A]
    withp = [p for p in P if p]
    s["protocol_count"] = len(withp)
    s["mean_subquestions"] = mean([len(p.get("subquestions") or []) for p in withp])
    s["changes_nonempty"] = sum(1 for p in withp if p.get("changes_vs_question"))
    s["mean_hypotheses"] = mean([len(p.get("researcher_hypotheses") or []) for p in withp])
    ps = Counter(v for a in A for v in (a["answer"].get("protocol_status") or {}).values())
    s["protocol_status"] = {k: ps.get(k, 0) for k in ("addressed", "unresolved", "not_answerable")}
    cross = 0
    for q, a in zip(qids, A):
        if any((e.get("document_id") or "")[:3] != q[:3] for e in a.get("evidence") or []):
            cross += 1
    s["cross_group_questions"] = cross
    ag = [agent_tokens(a.get("resource") or {}) for a in A]
    pr = [proto_tokens(a) for a in A]
    e2e = [x + y for x, y in zip(ag, pr)]
    s["agent_tokens"] = {"median": med(ag), "total": sum(ag)}
    s["protocol_tokens"] = {"median": med(pr), "total": sum(pr)}
    s["e2e_tokens"] = {"median": med(e2e), "total": sum(e2e)}
    for k in ("llm_calls", "tool_calls", "source_chars_shown", "seconds"):
        s["median_" + k] = med([(a.get("resource") or {}).get(k) or 0 for a in A])
    sc = [scores[q] for q in qids if q in scores]
    sc = [v for v in sc if v.get("scorable") and isinstance(v.get("answer"), dict)]
    s["scored_questions"] = len(sc)
    if sc:
        s["claim_coverage"] = mean([v["answer"]["claim_coverage"] for v in sc if v["answer"].get("claim_coverage") is not None])
        s["contradictions"] = sum(1 for v in sc if v["answer"].get("contradiction"))
        s["rubric_complete"] = sum(1 for v in sc if v["answer"].get("rubric_complete"))
        rt = [v.get("retrieval") or {} for v in sc]
        s["complete_evidence"] = sum(1 for r in rt if r.get("complete_evidence"))
        s["find_recall"] = mean([r["find_recall"] for r in rt if r.get("find_recall") is not None])
    return s


def f(x, nd=2):
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def cnt(d):
    return "/".join(f"{k}:{v}" for k, v in d.items()) or "-"


def main(argv):
    out = None
    if "--json" in argv:
        i = argv.index("--json")
        out = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    runs = {}
    for a in argv:
        name, _, d = a.partition("=")
        runs[name] = load_run(d)
    common = sorted(set.intersection(*[set(r[0]) for r in runs.values()]))
    summ = {n: summarize(a, sc, common) for n, (a, sc) in runs.items()}
    names = list(runs)

    def sc_row(label, fn):
        # scores shown only if present for the run
        return label, [fn(summ[n]) if "claim_coverage" in summ[n] else "n/a" for n in names]

    rows = [
        ("n", [s["n"] for s in summ.values()]),
        ("terminations", [cnt(s["terminations"]) for s in summ.values()]),
        ("status ans/part/abst", ["/".join(str(v) for v in s["status"].values()) for s in summ.values()]),
        ("verdict non-null", [s["verdict_non_null"] for s in summ.values()]),
        ("mean claims", [f(s["mean_claims"]) for s in summ.values()]),
        ("claims reported/derived/inferred (share)", ["/".join(f(v) for v in s["claim_type_share"].values()) for s in summ.values()]),
        ("questions with protocol", [s["protocol_count"] for s in summ.values()]),
        ("mean subquestions", [f(s["mean_subquestions"]) for s in summ.values()]),
        ("non-empty changes_vs_question", [s["changes_nonempty"] for s in summ.values()]),
        ("mean hypotheses", [f(s["mean_hypotheses"]) for s in summ.values()]),
        ("protocol_status addr/unres/not_answ", ["/".join(str(v) for v in s["protocol_status"].values()) for s in summ.values()]),
        ("cross-group questions", [s["cross_group_questions"] for s in summ.values()]),
        ("agent tokens median / total", [f"{f(s['agent_tokens']['median'],0)} / {s['agent_tokens']['total']}" for s in summ.values()]),
        ("protocol tokens median / total", [f"{f(s['protocol_tokens']['median'],0)} / {s['protocol_tokens']['total']}" for s in summ.values()]),
        ("end-to-end tokens median / total", [f"{f(s['e2e_tokens']['median'],0)} / {s['e2e_tokens']['total']}" for s in summ.values()]),
        ("median llm_calls", [f(s["median_llm_calls"], 1) for s in summ.values()]),
        ("median tool_calls", [f(s["median_tool_calls"], 1) for s in summ.values()]),
        ("median source_chars_shown", [f(s["median_source_chars_shown"], 0) for s in summ.values()]),
        ("median seconds", [f(s["median_seconds"], 1) for s in summ.values()]),
        ("scored (scorable) questions", [s["scored_questions"] for s in summ.values()]),
        sc_row("mean claim_coverage", lambda s: f(s["claim_coverage"])),
        sc_row("contradictions", lambda s: s["contradictions"]),
        sc_row("rubric_complete", lambda s: s["rubric_complete"]),
        sc_row("complete_evidence", lambda s: s["complete_evidence"]),
        sc_row("mean find_recall", lambda s: f(s["find_recall"])),
    ]
    print("| metric | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    for label, vals in rows:
        print(f"| {label} | " + " | ".join(str(v) for v in vals) + " |")
    print()
    print("| qid | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    per_q = {}
    for q in common:
        cells = []
        for n in names:
            a, sc = runs[n]
            st_ = a[q]["answer"].get("status")
            v = sc.get(q)
            cc = v["answer"].get("claim_coverage") if v and v.get("scorable") and isinstance(v.get("answer"), dict) else None
            cells.append(f"{st_}/{f(cc)}")
        per_q[q] = cells
        print(f"| {q} | " + " | ".join(cells) + " |")
    if out:
        Path(out).write_text(json.dumps({"common_questions": common, "summary": summ, "per_question": per_q}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
