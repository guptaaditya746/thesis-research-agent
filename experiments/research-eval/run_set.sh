#!/usr/bin/env bash
# Run every arm on one question set, each run with a fresh model-call cache (no answer is replayed from an earlier run).
#   bash experiments/research-eval/run_set.sh <set-name> <questions.jsonl> <gold.json> [runs...]     (default runs: 1 2 3)
#   e.g. bash experiments/research-eval/run_set.sh test data/seed/webis100/questions/test.questions.jsonl data/seed/webis100/questions/test.gold.json
# Arms per run: N (agent + evidence execution), F (agent, free answer), S (one call, free answer), N1 (one call,
# execution), A (minimal answerer). L (compiler-lite) runs once, in run 1. Model calls in parallel: EVQA_MAX_CALLS
# (default 50, raised from 8 on 8 Dec 2026); the four research arms run side by side and share those slots.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
SET=$1; Q=$(realpath "$2"); GOLD=$(realpath "$3"); shift 3
P=${EVAL_PARALLEL:-16}
cd "$REPO/backend"
export EVQA_MAX_CALLS=${EVQA_MAX_CALLS:-50}
for run in ${@:-1 2 3}; do
  ROOT=$REPO/runs/research/$SET/run$run
  mkdir -p "$ROOT"; cp "$Q" "$ROOT/questions.jsonl"
  export EVQA_LM_CACHE=$ROOT/llm-cache.jsonl
  uv run python -m evqa.research --questions-file "$Q" --out "$ROOT/N" --parallel "$P" > "$ROOT/N.log" 2>&1 &
  uv run python -m evqa.research --questions-file "$Q" --out "$ROOT/F" --mode free --parallel "$P" > "$ROOT/F.log" 2>&1 &
  uv run python -m evqa.research --questions-file "$Q" --out "$ROOT/S" --mode free --turns 1 --parallel "$P" > "$ROOT/S.log" 2>&1 &
  uv run python -m evqa.research --questions-file "$Q" --out "$ROOT/N1" --turns 1 --parallel "$P" > "$ROOT/N1.log" 2>&1 &
  EVAL_DOMAIN=webis100 EVAL_ROOT=$REPO/runs/research/$SET EVAL_POOL=$P uv run python ../experiments/compiler-eval/arms.py minimal run$run own > "$ROOT/A.log" 2>&1 &
  if [ "$run" = 1 ]; then
    EVAL_DOMAIN=webis100 EVAL_ROOT=$REPO/runs/research/$SET EVAL_POOL=$P uv run python ../experiments/compiler-eval/arms.py lite run$run > "$ROOT/L.log" 2>&1 &
  fi
  wait
  rm -f "$ROOT"/*/summary.json
  (cd "$REPO" && python3 experiments/research-eval/score.py "$ROOT" "$GOLD" > "$ROOT/score.log" 2>&1)
  echo "done run$run"
done
echo "done all runs"
