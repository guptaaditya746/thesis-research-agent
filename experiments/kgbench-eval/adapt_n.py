"""N eval records (eval-record-v1, qid H05_Q03) -> scorer records for one collection. Run inside backend env:
cd backend && uv run --no-sync python ../experiments/kgbench-eval/adapt_n.py LIB N_ANSWERS_DIR COLLECTION OUTDIR [--cited] [--global]
passages = exact char spans shown to N (exposure ledger; --cited: only spans its claims cite), own-collection papers
only, empty spans dropped, neighbours merged (evqa.research.record.scorer_view). The record's qid becomes the
collection's original id (Q03).
--global (for thesis-scorer score_global): COLLECTION may be ALL; spans of EVERY paper are kept under global ids
(H05_PaperA) and the qid stays global (H05_Q03). Without --global the old behaviour is unchanged."""
import json, sys
from pathlib import Path
from evqa.research.record import scorer_view
lib, src, cid, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
cited = "--cited" in sys.argv[5:]
glob = "--global" in sys.argv[5:]
mp = json.loads((lib / "private/map.json").read_text()); out.mkdir(parents=True, exist_ok=True)
if glob:
    own = {lid: lid for lid in mp["papers"]}
else:
    own = {lid: v["ledger_id"] for lid, v in mp["papers"].items() if v["collection"] == cid}
pattern = "*_Q*.record.json" if glob and cid == "ALL" else f"{cid}_Q*.record.json"
n = 0
for f in sorted(src.glob(pattern)):
    rec = json.loads(f.read_text())
    view = scorer_view(rec, own, cited_only=cited)
    view["qid"] = rec["qid"] if glob else mp["questions"][rec["qid"]]["orig"]
    (out / f"{view['qid']}.json").write_text(json.dumps(view, indent=1)); n += 1
print(cid, "records", n)
