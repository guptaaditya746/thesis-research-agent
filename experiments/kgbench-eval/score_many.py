"""Score many (collection, answers) pairs with ONE NLI model load (same model, revision and logic as score_gpu.py).

usage (inside the thesis-scorer env):  python score_many.py KGBENCH_DIR SCORER_IN_DIR SCORES_DIR [--force]
SCORER_IN_DIR holds <H01>.<variant>/ answer folders; each is scored against KGBENCH_DIR/heldout_<H01> and written
to SCORES_DIR/<H01>.<variant>.json. Existing score files are kept unless --force.
"""
import json, sys, time
from pathlib import Path
from thesis_scorer import kgbench

sys.argv, force = [a for a in sys.argv if a != "--force"], "--force" in sys.argv
sys.path.insert(0, str(Path(__file__).parent))
kg, src, dst = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
import score_gpu_model  # noqa: E402  (the GPU model class, without score_gpu.py's command-line part)

m = score_gpu_model.GpuMiniLM()
print("device", m.dev, flush=True)
dst.mkdir(parents=True, exist_ok=True)
for d in sorted(p for p in src.iterdir() if p.is_dir()):
    cid, variant = d.name.split(".", 1)
    out = dst / f"{d.name}.json"
    if out.exists() and not force:
        continue
    records = {}
    for p in d.glob("*.json"):
        r = json.loads(p.read_text())
        if isinstance(r, dict) and r.get("qid"):
            if r["qid"] in records:
                raise ValueError(f"Duplicate question: {r['qid']}")
            records[r["qid"]] = r
    t0 = time.monotonic()
    res = kgbench.score(kg / f"heldout_{cid}", records, m)
    out.write_text(json.dumps(res, indent=2) + "\n")
    print(d.name, round(time.monotonic() - t0, 1), "s", res["summary"].get("rubric_complete"), flush=True)
