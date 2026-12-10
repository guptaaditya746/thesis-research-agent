#!/bin/bash
# usage: run_n.sh LIB OUTDIR [PARALLEL]   (N = evqa.research, execute mode, 50 turns, Haiku)
# N reads LIB/public only: the papers (public/data) and the question texts (public/questions.jsonl).
# From runs/kgbench/heldout_eval/scripts/run_n.sh; the repo is found from this file's place.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd)
LIB=$(realpath "$1"); OUT=$(realpath -m "$2"); mkdir -p "$OUT"
cd "$R/backend"
EVQA_DATA=$LIB/public/data EVQA_LM_CACHE=$OUT/llm-cache.jsonl EVQA_MAX_CALLS=${3:-10} EVQA_LLM_LOG=$OUT/llm-calls.jsonl \
  uv run --no-sync python -m evqa.research --domain heldout --questions-file "$LIB/public/questions.jsonl" --out "$OUT/answers" \
  --mode execute --turns 50 --parallel ${3:-10} > "$OUT/run.log" 2>&1
