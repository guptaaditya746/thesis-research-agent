"""Run the answering systems on kgbench collections and score them: the whole pipeline of one evaluation run.

    python run_eval.py EVALDIR        # reads EVALDIR/request.json, writes everything else into EVALDIR

request.json: {"collections": [folder names under runs/kgbench], "questions": {collection: [ids]} (optional: all),
               "systems": ["N", "PaperQA2"], "parallel": 10, "shards": 4, "slurm_job": "12195"}

Steps (the same commands as runs/kgbench/heldout_eval/scripts, which this folder was copied from):
1. library  build_library.py -> EVALDIR/lib (public: papers and question texts; private: the id map). The systems
            are pointed at lib/public only; no gold, ledger or manifest is ever given to them.
2. N        run_n.sh: evqa.research (redesigned, autonomous), Haiku -> EVALDIR/N/answers/<key>_<Qid>.json + .record.json
   PaperQA2 run_pqa.sh: the PaperQA2 agent with the Claude gateway and the MiniLM embedding on the GPU of the Slurm
            job (never on a CPU) -> EVALDIR/pqa/shard*/answers, copied to EVALDIR/pqa/answers. Both run side by side.
3. score    adapt_n.py / adapt_pqa.py -> EVALDIR/scorer_in/<key>.<N|pqa>/, then score_gpu.py (thesis-scorer, on the
            GPU job when it runs, else on this machine's CPU: same model and logic) -> EVALDIR/scores/<key>.<N|pqa>.json
            and, with both systems, compare-kgbench -> <key>.cmp.json.

EVALDIR/job.json is the progress record: {"state": running | done | failed | cancelled, "steps": {name: {state,
started, ended, error}}, "scored_on": "gpu" | "cpu"}. A failed system does not stop the other one or the scoring of
what exists. SIGTERM (Cancel in the web app, which signals the whole process group) records "cancelled".
Only the standard library is used here; each step runs in the environment of its own project (uv run --no-sync).
"""
import json, os, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
KG = REPO / "runs" / "kgbench"
DIRS = {"N": "N", "PaperQA2": "pqa"}

E = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
job = {"state": "running", "started": time.time(), "steps": {}}
lock = threading.RLock()       # re-entrant: the SIGTERM handler saves too


def save():
    with lock:
        tmp = E / "job.json.tmp"
        tmp.write_text(json.dumps(job, indent=1), encoding="utf-8")
        tmp.replace(E / "job.json")


def step(name, fn):
    job["steps"][name] = {"state": "running", "started": time.time()}
    save()
    try:
        note = fn()
        job["steps"][name].update(state="done", ended=time.time(), **({"note": note} if note else {}))
    except Exception as e:  # noqa: BLE001 - recorded; the other steps go on
        job["steps"][name].update(state="failed", ended=time.time(), error=f"{type(e).__name__}: {e}"[:400])
    save()
    return job["steps"][name]["state"] == "done"


def sh(cmd, cwd=None, log=None):
    with open(log or os.devnull, "ab") as out:
        code = subprocess.call(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    if code != 0:
        raise RuntimeError(f"{Path(str(cmd[0])).name} {Path(str(cmd[1])).name if len(cmd) > 1 else ''} ended with code {code}"
                           + (f" (see {Path(log).name})" if log else ""))


def slurm_running(job_id):
    try:
        out = subprocess.run(["squeue", "-j", str(job_id), "-h", "-o", "%T"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return out.returncode == 0 and out.stdout.strip() == "RUNNING"


def merge_pqa():
    """The shards' answers in one folder (the newest file of a question wins)."""
    dest = E / "pqa" / "answers"
    dest.mkdir(parents=True, exist_ok=True)
    for f in sorted(E.glob("pqa/shard*/answers/*.json"), key=lambda p: p.stat().st_mtime):
        shutil.copyfile(f, dest / f.name)
    return len(list(dest.glob("*.json")))


def main():
    req = json.loads((E / "request.json").read_text(encoding="utf-8"))
    systems = [s for s in ("N", "PaperQA2") if s in req["systems"]]
    slurm = str(req.get("slurm_job") or "12195")
    lib = E / "lib"
    signal.signal(signal.SIGTERM, lambda *_: (job.update(state="cancelled", ended=time.time()), save(), os._exit(143)))
    save()

    if not step("library", lambda: sh([sys.executable, str(HERE / "build_library.py"), str(lib), "--collections",
                                       ",".join(req["collections"]), "--questions", str(E / "request.json")], log=E / "library.log")):
        job.update(state="failed", ended=time.time())
        return save()
    names = json.loads((lib / "private/collections.json").read_text(encoding="utf-8"))      # key -> collection folder

    def run_n():
        sh(["bash", str(HERE / "run_n.sh"), str(lib), str(E / "N"), str(req.get("parallel") or 10)], log=E / "N.launch.log")

    def run_pqa():
        if not slurm_running(slurm):
            raise RuntimeError(f"Slurm job {slurm} is not running: PaperQA2 needs its GPU for the embedding")
        try:
            sh(["bash", str(HERE / "run_pqa.sh"), str(lib), str(E / "pqa"), str(req.get("shards") or 4), slurm], log=E / "pqa.launch.log")
        finally:
            merge_pqa()

    runners = {"N": run_n, "PaperQA2": run_pqa}
    threads = [threading.Thread(target=step, args=(s, runners[s])) for s in systems]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    def score():
        on_gpu = slurm_running(slurm)
        lines = [f"cd {REPO}/services/thesis-scorer"]
        for cid, run in names.items():
            done = []
            for s in systems:
                d = DIRS[s]
                if not list((E / d / "answers").glob(f"{cid}_*.json")):
                    continue                                   # this system has no answer for this collection
                adapt = "adapt_n.py" if s == "N" else "adapt_pqa.py"
                sh(["uv", "run", "--no-sync", "python", str(HERE / adapt), str(lib), str(E / d / "answers"), cid,
                    str(E / "scorer_in" / f"{cid}.{d}")], cwd=REPO / "backend", log=E / "score.log")
                lines.append(f"HF_HUB_OFFLINE=1 uv run --no-sync python {HERE}/score_gpu.py {KG}/{run} {E}/scorer_in/{cid}.{d} "
                             f"{E}/scores/{cid}.{d}.json >> {E}/scores/{cid}.log 2>&1")
                done.append(d)
            if done == ["N", "pqa"]:
                lines.append(f"uv run --no-sync thesis-scorer compare-kgbench {E}/scores/{cid}.N.json {E}/scores/{cid}.pqa.json "
                             f"--out {E}/scores/{cid}.cmp.json >> {E}/scores/{cid}.log 2>&1")
        if len(lines) == 1:
            raise RuntimeError("no answers to score")
        (E / "scores").mkdir(exist_ok=True)
        (E / "node_score.sh").write_text("\n".join(lines) + "\n", encoding="utf-8")
        job["scored_on"] = "gpu" if on_gpu else "cpu"
        head = ["srun", f"--jobid={slurm}", "--overlap", "--cpu-bind=none", "-n1", "-c8"] if on_gpu else []
        sh([*head, "bash", str(E / "node_score.sh")], log=E / "score.log")
        return None if on_gpu else f"Slurm job {slurm} is not running: scored on this machine's CPU (same model)"

    step("score", score)
    job.update(state="done" if all(s["state"] == "done" for s in job["steps"].values()) else "failed", ended=time.time())
    save()


if __name__ == "__main__":
    if E is None or not (E / "request.json").is_file():
        raise SystemExit("usage: run_eval.py EVALDIR   (EVALDIR/request.json must exist)")
    main()
