"""`evqa` command line.

  evqa run --config <yaml>     run the QA pipeline on a config (resumable), then score it (--no-eval: do not)
  evqa eval <run_dir>          score a run folder against its domain's frozen gold file (evqa/scoring.py)
  evqa gold-export <domain>    write the scorer's gold file of a domain and split (thesis-scorer input)
  evqa compare <run_dir>...    side-by-side Markdown of run folders
  evqa doctor                  preflight before a long run: gateway, claude, Slurm time, disk, git (exit 1 on FAIL)
The Webis benchmark has no frozen gold file here: run it with --no-eval and score it with thesis-scorer.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

# Dec 2026: the scorer's text reader and judge are Claude Haiku through evqa.claude_gateway (no Qwen default).
SCORER_MODEL = "claude:claude-haiku-5-5"
CLAUDE_GATEWAY_URL = "http://127.0.0.1:4199/v1"
SCORER_HELP = ("L3-text reader / judge: claude:<model> (Claude gateway at $CLAUDE_GATEWAY_URL, default "
               f"{CLAUDE_GATEWAY_URL}) or qwen:<LiteLLM model> (default {SCORER_MODEL})")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="evqa")
    sub = p.add_subparsers(required=True)
    r = sub.add_parser("run", help="run the QA pipeline on a config (resumable), then score it")
    r.add_argument("--config", type=Path, required=True)
    r.add_argument("--no-eval", action="store_true", help="skip scoring the run folder")
    r.add_argument("--text", action="store_true", help="also score the answer text (L3-text, LLM; see eval --text)")
    r.add_argument("--text-model", default=SCORER_MODEL, help=SCORER_HELP)
    r.add_argument("--judge-model", default=SCORER_MODEL, help=SCORER_HELP)
    r.set_defaults(fn=pipeline_run)
    e = sub.add_parser("eval", help="score a run folder (writes eval.json)")
    e.add_argument("run_dir", type=Path)
    e.add_argument("--domain", default=None, help="default: domain in <run_dir>/config.yaml (must agree)")
    e.add_argument("--text", action="store_true",
                   help="also score the answer text, the same way for evqa and baseline runs (L3-text, "
                        "thesis_scorer.text; LLM reader + blind judge, cached)")
    e.add_argument("--text-model", default=SCORER_MODEL, help=SCORER_HELP)
    e.add_argument("--judge-model", default=SCORER_MODEL, help=SCORER_HELP)
    e.set_defaults(fn=eval_run)
    ge = sub.add_parser("gold-export", help="write the scorer's gold file of a domain and split (thesis-scorer input)")
    ge.add_argument("domain")
    ge.add_argument("--split", default="test", choices=["practice", "test"])
    ge.add_argument("--out", type=Path, required=True)
    ge.set_defaults(fn=gold_export)
    c = sub.add_parser("compare", help="side-by-side Markdown of run folders (per-question part: practice only)")
    c.add_argument("run_dirs", type=Path, nargs="+")
    c.add_argument("--out", type=Path, default=None, help="default runs/evqa/compare-<YYYY-MM-DD>.md")
    c.set_defaults(fn=compare_runs)
    d = sub.add_parser("doctor", help="preflight checks before a long run (exit 1 on any FAIL)")
    d.add_argument("--config", type=Path, default=None, help="run config; its steps decide which backends to check")
    d.add_argument("--backend", choices=["qwen", "claude", "openrouter"], default=None,
                   help="check this backend instead of the config's (no config, no backend: qwen)")
    d.add_argument("--claude", action="store_true", help="also check the Claude CLI")
    d.add_argument("--min-hours", type=float, default=2.0, help="warn when the Slurm job has less time left")
    d.set_defaults(fn=doctor_run)
    a = p.parse_args(argv)
    return a.fn(a)


def pipeline_run(a: argparse.Namespace) -> int:
    from evqa import run as evqa_run          # lazy: loads dspy
    code = evqa_run.cli_run(a)
    if not a.no_eval:
        from evqa import scoring
        from evqa.contracts import RunConfig
        cfg = RunConfig.load(a.config)
        if not scoring.frozen(cfg.domain):
            print(f"not scored: {cfg.domain} has no frozen gold file here (score it with thesis-scorer)")
            return code
        eval_run(argparse.Namespace(run_dir=evqa_run.ROOT / cfg.run_id(), domain=cfg.domain, text=a.text,
                                    text_model=a.text_model, judge_model=a.judge_model))
    return code


def compare_runs(a: argparse.Namespace) -> int:
    from evqa.compare import run_cli
    return run_cli(a)


def doctor_run(a: argparse.Namespace) -> int:
    from evqa import doctor
    return doctor.main(a)


def run_domain(run_dir: Path, domain: str | None) -> str:
    """The run's domain from <run_dir>/config.yaml; an explicit `domain` must agree with it."""
    from evqa.contracts import RunConfig
    cfg_path = Path(run_dir) / "config.yaml"
    if not cfg_path.is_file():
        if domain is None:
            raise SystemExit(f"{cfg_path} is missing: pass --domain")
        return domain
    got = RunConfig.load(cfg_path).domain
    if domain is not None and domain != got:
        raise SystemExit(f"--domain {domain} disagrees with {cfg_path} (domain: {got}); drop --domain")
    return got


def eval_run(a: argparse.Namespace) -> int:
    """Score a run folder with the scorer service (evqa/scoring.py -> services/thesis-scorer)."""
    from evqa import scoring
    domain = run_domain(a.run_dir, a.domain)
    out = scoring.score_run(a.run_dir, domain=domain)
    print(json.dumps(out["totals"], indent=2))
    if getattr(a, "text", False):
        specs = [getattr(a, "text_model", None) or SCORER_MODEL, getattr(a, "judge_model", None) or SCORER_MODEL]
        reader, judge = (scorer_model(m) for m in specs)
        with scorer_endpoint(specs):
            got = scoring.score_text(a.run_dir, reader=reader, judge_model=judge)
        print(json.dumps({k: v for k, v in got["totals"].items() if k != "per_type"}, indent=2))
    return 0


def scorer_model(spec: str) -> str:
    """The model name the scorer calls: 'orch-model' or 'qwen:orch-model' -> 'orch-model';
    'claude:claude-haiku-5-5' -> 'claude-haiku-5-5' (served by evqa.claude_gateway, see scorer_endpoint)."""
    backend, _, model = spec.partition(":")
    if model and backend not in ("qwen", "claude"):
        raise SystemExit(f"model {spec!r}: the scorer calls LiteLLM models only (e.g. orch-model, or "
                         "claude:claude-haiku-5-5 through evqa.claude_gateway)")
    return model or backend


@contextmanager
def scorer_endpoint(specs: list[str]):
    """While scoring, point LITELLM_BASE_URL (read by thesis_scorer.llm when it makes its client) at the Claude
    gateway when the reader and judge are Claude models; restored afterwards. A Claude and a Qwen model in one
    scoring run would share that one URL, so the mix is refused."""
    claude = [s.startswith("claude") for s in specs]
    if any(claude) and not all(claude):
        raise SystemExit(f"reader and judge must both be claude:... or both Qwen models, got {specs}")
    if not all(claude):
        yield
        return
    old = os.environ.get("LITELLM_BASE_URL")
    os.environ["LITELLM_BASE_URL"] = os.environ.get("CLAUDE_GATEWAY_URL") or CLAUDE_GATEWAY_URL
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("LITELLM_BASE_URL", None)
        else:
            os.environ["LITELLM_BASE_URL"] = old


def gold_export(a: argparse.Namespace) -> int:
    """The scorer's gold file for a domain and split (input of `thesis-scorer score`)."""
    from evqa import scoring
    out = scoring.gold_file(a.domain, a.split)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{a.out}: {len(out['questions'])} questions, {len(out['facts'])} facts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
