"""Build the library one evaluation run reads, from finished kgbench collections.

    build_library.py OUTDIR --collections heldout_H03,my_run [--questions FILE] [--runs DIR]

Writes OUTDIR/public/data/dataset/heldout/<H03_PaperA>/paper.md (what N reads), OUTDIR/public/pqa_data/<H03papera>/paper.md
(what PaperQA2 reads), OUTDIR/public/questions.jsonl ({qid, question} only) and OUTDIR/private/{map.json, status.json,
collections.json}. FILE is a JSON object with "questions": {collection: [question ids]}; a collection it does not
name keeps all its questions.

Only public/papers and public/questions.json of a collection reach OUTDIR/public. private/manifest.json (status) and
private/ledger.json (the paper ids) are read too, but nothing of them is written under public/: no gold, no evidence.

Each collection gets a short key used in every id of the run (H03_Q01, H03_PaperA): heldout_H03 keeps H03 (as in
runs/kgbench/heldout_eval), any other collection gets C01, C02, ... in the order given. collections.json maps the
key back to the collection folder. Generalised from runs/kgbench/heldout_eval/scripts/build_library.py.
"""
import json, re, shutil, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FINAL = {"ok", "development_only", "insufficient_questions", "integrity_failed"}


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def keys(runs):
    """collection folder name -> short key (letters and digits only, no underscore)."""
    out, n = {}, 0
    for run in runs:
        m = re.fullmatch(r"heldout_(H\d+)", run)
        if m:
            out[run] = m.group(1)
        else:
            n += 1
            out[run] = f"C{n:02d}"
    return out


def main():
    out = Path(sys.argv[1])
    kg = Path(arg("--runs", REPO / "runs" / "kgbench"))
    runs = [r for r in arg("--collections", "").split(",") if r]
    picked = (json.loads(Path(arg("--questions")).read_text(encoding="utf-8")).get("questions") or {}) if arg("--questions") else {}
    if not runs:
        raise SystemExit("give --collections")
    if out.exists():
        shutil.rmtree(out)
    ds = out / "public/data/dataset/heldout"
    ds.mkdir(parents=True)
    (out / "private").mkdir(parents=True)
    mp, status, qs, flags, names = {"papers": {}, "questions": {}}, {}, [], [], {}
    for run, cid in keys(runs).items():
        d = kg / run
        mf = d / "private/manifest.json"
        st = json.loads(mf.read_text(encoding="utf-8")).get("status") if mf.exists() else None
        if st not in FINAL:
            raise SystemExit(f"collection {run} is not finished (status {st})")
        status[cid], names[cid] = st, run
        ids = {}
        led = d / "private/ledger.json"
        if led.exists():
            for pid, doc in json.loads(led.read_text(encoding="utf-8"))["documents"].items():
                ids[Path(doc["file"]).name] = pid
        for f in sorted((d / "public/papers").glob("*.md")):
            pid = ids.get(f.name) or "Paper" + f.stem.split("_")[-1].upper()
            lid = f"{cid}_{pid}"
            (ds / lid).mkdir()
            shutil.copyfile(f, ds / lid / "paper.md")
            pd = out / "public/pqa_data" / lid.replace("_", "").capitalize()
            pd.mkdir(parents=True)
            shutil.copyfile(f, pd / "paper.md")
            mp["papers"][lid] = {"collection": cid, "ledger_id": pid, "file": f"{run}/public/papers/{f.name}"}
        want = picked.get(run)
        for q in json.loads((d / "public/questions.json").read_text(encoding="utf-8")):
            if want is not None and q["id"] not in want:
                continue
            qid, text = f"{cid}_{q['id']}", q["question"]
            if re.search(r"\b[HC]\d\d\b|Paper[A-Z]\b|\bQ\d\d\b", text):
                flags.append(qid)
            qs.append({"qid": qid, "question": text})
            mp["questions"][qid] = {"collection": cid, "orig": q["id"]}
    (out / "public/questions.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in qs), encoding="utf-8")
    (out / "private/map.json").write_text(json.dumps(mp, indent=1), encoding="utf-8")
    (out / "private/status.json").write_text(json.dumps(status, indent=1), encoding="utf-8")
    (out / "private/collections.json").write_text(json.dumps(names, indent=1), encoding="utf-8")
    print(f"collections {names}\npapers {len(mp['papers'])} questions {len(qs)} flagged-question-text {flags}")


if __name__ == "__main__":
    main()
