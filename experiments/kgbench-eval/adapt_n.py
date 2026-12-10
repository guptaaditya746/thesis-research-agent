"""N raw records (qid H05_Q03) -> scorer records for one collection. Run inside backend env:
cd backend && uv run --no-sync python ../experiments/kgbench-eval/adapt_n.py LIB N_ANSWERS_DIR COLLECTION OUTDIR
answer = N sentence; papers_opened = papers of seen + evidence objects (ledger ids; foreign papers keep H##_ ids);
passages = exact char ranges of paragraphs/tables that N was shown in full (kit.seen), own-collection papers only."""
import json, sys
from pathlib import Path
from evqa.research.structure import read_paper
lib, src, cid, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
mp = json.loads((lib / "private/map.json").read_text()); out.mkdir(parents=True, exist_ok=True)
docs = {}
def doc(lid):
    if lid not in docs: docs[lid] = read_paper(lid, (lib / f"public/data/dataset/heldout/{lid}/paper.md").read_text())
    return docs[lid]
own = {lid: v["ledger_id"] for lid, v in mp["papers"].items() if v["collection"] == cid}
n = 0
for f in sorted(src.glob(f"{cid}_Q*.json")):
    d = json.loads(f.read_text()); orig = mp["questions"][d["qid"]]["orig"]
    refs = list(d.get("seen", [])) + [e["ref"] for e in d.get("evidence", [])]
    pids = sorted({r.split("/", 1)[0] for r in refs})
    opened = sorted({own.get(p, p) for p in pids})
    passages = []
    for r in sorted(set(refs)):
        p = r.split("/", 1)[0]
        if p in own and r in doc(p).objects and doc(p).objects[r].kind in ("text", "table"):
            o = doc(p).objects[r]; passages.append({"paper": own[p], "start": o.start, "end": o.end})
    err = d.get("status") == "error"
    rec = {"qid": orig, "system": "evqa-N", "answer": None if err else d["sentence"], "status": d.get("status"),
           "papers_opened": opened, "passages": passages, "seconds": d.get("seconds"),
           "cost": (d.get("cost") or {}).get("total")}
    if err: rec["error"] = d["sentence"]
    (out / f"{orig}.json").write_text(json.dumps(rec, indent=1)); n += 1
print(cid, "records", n)
