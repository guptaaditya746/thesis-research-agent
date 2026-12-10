"""Compare score files of several systems on the questions all of them answered (a pilot subset).

usage: python compare_subset.py NAME=DIR:SUFFIX ...      e.g.  new=runs/kgbench/eval/pilot_n2_auto/scores:N
       (DIR holds <collection>.<SUFFIX>.json score files of thesis-scorer score-kgbench)
Prints one row per system: n, claim coverage, caveat coverage, contradictions, rubric complete, paper pass,
complete evidence, mean find recall, median source tokens. Only the standard library.
"""
import json, statistics, sys
from pathlib import Path

systems = {}
for arg in sys.argv[1:]:
    name, rest = arg.split("=", 1)
    d, suf = rest.rsplit(":", 1)
    qs = {}
    for f in sorted(Path(d).glob(f"H??.{suf}.json")):
        for q, v in json.loads(f.read_text())["questions"].items():
            qs[f"{f.name[:3]}_{q}"] = v
    systems[name] = qs
common = sorted(set.intersection(*({k for k, v in q.items() if v.get("scorable")} for q in systems.values())))
print(f"{len(common)} common questions")
cols = "n claim caveat contra rubric paper complete recall src_tok".split()
print(f"{'system':10}" + "".join(f"{c:>9}" for c in cols))
for name, qs in systems.items():
    rows = [qs[q] for q in common if qs[q].get("scorable")]
    a = [r["answer"] for r in rows if r.get("answer")]
    rt = [r["retrieval"] for r in rows if r.get("retrieval")]
    mean = lambda xs: round(statistics.mean(xs), 2) if xs else None  # noqa: E731
    vals = [len(rows), mean([x["claim_coverage"] for x in a if x.get("claim_coverage") is not None]),
            mean([x["caveat_coverage"] for x in a if x.get("caveat_coverage") is not None]),
            sum(bool(x.get("contradiction")) for x in a), sum(bool(x.get("rubric_complete")) for x in a),
            sum(bool(x.get("paper_pass")) for x in rt), sum(bool(x.get("complete_evidence")) for x in rt),
            mean([x["find_recall"] for x in rt if x.get("find_recall") is not None]),
            statistics.median([r["source_tokens_shown"] for r in rows if r.get("source_tokens_shown") is not None] or [0])]
    print(f"{name:10}" + "".join(f"{str(v):>9}" for v in vals))
