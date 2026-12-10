#!/bin/bash
# usage: run_n.sh LIB OUTDIR [PARALLEL] [MODE]   (N = evqa.research, redesigned System N, Haiku)
# MODE: autonomous (default) | llm-protocol. N reads LIB/public only: the papers (public/data/dataset/heldout) and
# the question texts (public/questions.jsonl). The original N (BM25, execute mode) is in git 8d30b50cd.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd)
LIB=$(realpath "$1"); OUT=$(realpath -m "$2"); mkdir -p "$OUT"
cd "$R/backend"
EVQA_LM_CACHE=$OUT/llm-cache.jsonl EVQA_MAX_CALLS=${3:-10} EVQA_LLM_LOG=$OUT/llm-calls.jsonl \
  uv run --no-sync python -m evqa.research batch --docs "$LIB/public/data/dataset/heldout" \
  --questions-file "$LIB/public/questions.jsonl" --out "$OUT/answers" --mode "${4:-autonomous}" \
  --parallel ${3:-10} > "$OUT/run.log" 2>&1
