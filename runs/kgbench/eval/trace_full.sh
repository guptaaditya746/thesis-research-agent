#!/bin/bash
# Traceability score (trace-v1) on the full 181-question runs; GPU, no LLM calls.
set -e
R=/mnt/ceph/storage/data-tmp/current/xepi3167/thesis/thesis-research-agent; E=$R/runs/kgbench/eval
cd $R/services/thesis-scorer; export HF_HUB_OFFLINE=1
uv run --no-sync python $R/experiments/kgbench-eval/trace_score.py $R/runs/kgbench/heldout_eval/full/lib/public/data/dataset/heldout $E/full_global/trace.json \
  N:N_auto=$E/full_n_auto/answers N:N_llm-protocol=$E/full_n_llm-protocol/answers PQA:pqa=$R/runs/kgbench/heldout_eval/full/pqa/answers 2>&1 | grep -v -i "warn\|indices"
