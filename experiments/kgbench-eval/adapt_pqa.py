"""PaperQA2 raw records (qid H05_Q03) -> scorer records for one collection. Contexts keep their (namespaced) paper id;
contexts of own papers are renamed to ledger ids, foreign ones are dropped from `contexts` but their papers go into
`foreign_papers` (record keeps `contexts` so the scorer maps chunks itself; foreign contexts cannot be offset-mapped
in this collection's papers and are removed; paper ids are counted as opened through `citations_foreign`).
usage: adapt_pqa.py LIB PQA_ANSWERS_DIR COLLECTION OUTDIR [--global]  (COLLECTION is the short key, e.g. H03 or C01)
--global (for thesis-scorer score_global): COLLECTION may be ALL; contexts of EVERY paper are kept under global ids
(H03_PaperA), none are dropped, and the qid stays global (H03_Q01). Without --global the old behaviour is unchanged."""
import json, sys
from pathlib import Path
lib, src, cid, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
glob = "--global" in sys.argv[5:]
mp = json.loads((lib / "private/map.json").read_text()); out.mkdir(parents=True, exist_ok=True)
# PaperQA2 ids: no underscore, capitalize()d (it capitalizes the title in the citation, so only such ids are found again)
back_map = {lid.replace("_", "").capitalize(): lid for lid in mp["papers"]}
back = lambda p: back_map.get(p, p)
if glob:
    own = {lid: lid for lid in mp["papers"]}
else:
    own = {lid: v["ledger_id"] for lid, v in mp["papers"].items() if v["collection"] == cid}
pattern = "*_Q*.json" if glob and cid == "ALL" else f"{cid}_Q*.json"
n = 0
for f in sorted(src.glob(pattern)):
    d = json.loads(f.read_text()); orig = d["qid"] if glob else mp["questions"][d["qid"]]["orig"]
    ctx = d.get("contexts") or []
    foreign = sorted({c["paper"] for c in ctx if c.get("paper") not in own})
    rec = {**d, "qid": orig, "question_sent": None, "contexts": [{**c, "paper": own[back(c["paper"])]} for c in ctx if back(c.get("paper","")) in own],
           "citations": sorted({own.get(back(c), back(c)) for c in d.get("citations", [])}), "foreign_papers": [back(x) for x in foreign]}
    rec.pop("question_sent")
    (out / f"{orig}.json").write_text(json.dumps(rec, indent=1)); n += 1
print(cid, "records", n)
