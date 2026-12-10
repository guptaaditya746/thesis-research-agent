#!/bin/bash
# Full 181-question comparison, whole-corpus scoring (judge sentence-windows-v3, scorer 8dae2ac, gold fixes in runs/kgbench/validation).
set -e
R=/mnt/ceph/storage/data-tmp/current/xepi3167/thesis/thesis-research-agent; E=$R/runs/kgbench/eval; L=$R/runs/kgbench/heldout_eval/full/lib
cd $R/backend
for m in auto llm-protocol; do
  uv run --no-sync python $R/experiments/kgbench-eval/adapt_n.py $L $E/full_n_$m/answers ALL $E/full_global/in_N_$m --global
  uv run --no-sync python $R/experiments/kgbench-eval/adapt_n.py $L $E/full_n_$m/answers ALL $E/full_global/in_N_$m.cited --global --cited
done
python3 $R/experiments/kgbench-eval/adapt_pqa.py $L $R/runs/kgbench/heldout_eval/full/pqa/answers ALL $E/full_global/in_pqa --global
cd $R/services/thesis-scorer
export HF_HUB_OFFLINE=1
for v in N_auto N_auto.cited N_llm-protocol N_llm-protocol.cited pqa; do
  uv run --no-sync python $R/experiments/kgbench-eval/score_global.py $R/runs/kgbench $E/full_global/in_$v $E/full_global/score_$v.json 2>&1 | grep -v -i "warn\|indices"
done
