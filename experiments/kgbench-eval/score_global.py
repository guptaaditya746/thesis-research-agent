"""Score one answers folder against the WHOLE corpus (all heldout_H?? collections, global ids), one NLI model load.
Same model, revision and logic as score_gpu.py; the only change is scope: no collection filter on passages.
Answers come from adapt_n.py / adapt_pqa.py with --global (qid H03_Q01, papers H03_PaperA).

usage (inside the thesis-scorer env):  python score_global.py KGBENCH_DIR ANSWERS_DIR OUT.json [GOLD_FIXES.json]
GOLD_FIXES defaults to KGBENCH_DIR/validation/gold_fixes.json (the current version).
"""
import json, sys, time
from pathlib import Path
from thesis_scorer import kgbench

sys.path.insert(0, str(Path(__file__).parent))
import score_gpu_model  # noqa: E402

kg, src, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
fixes = Path(sys.argv[4]) if len(sys.argv) > 4 else None
records = {}
for p in sorted(src.glob("*.json")):
    r = json.loads(p.read_text())
    if isinstance(r, dict) and r.get("qid"):
        if r["qid"] in records:
            raise ValueError(f"Duplicate question: {r['qid']}")
        records[r["qid"]] = r
m = score_gpu_model.GpuMiniLM()
print("device", m.dev, flush=True)
t0 = time.monotonic()
res = kgbench.score_global(kg, records, m, fixes=fixes)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(res, indent=2) + "\n")
print(out, round(time.monotonic() - t0, 1), "s", res["summary"], flush=True)
