#!/bin/bash
# Gold fix file v3 (review decisions), same answers and judge; run on the GPU node.
set -e
R=/mnt/ceph/storage/data-tmp/2026/xepi3167/thesis/thesis-research-agent; E=$R/runs/kgbench/eval; O=$E/full_global_gold
cd $R/services/thesis-scorer; export HF_HUB_OFFLINE=1
for v in N_auto N_llm-protocol pqa N_auto.cited N_llm-protocol.cited; do
  [ -f $O/score_${v}_goldv3.json ] || .venv/bin/python $R/experiments/kgbench-eval/score_global.py $R/runs/kgbench $E/full_global/in_$v $O/score_${v}_goldv3.json $R/runs/kgbench/validation/gold_fixes.json 2>&1 | grep -v -i "warn\|indices"
done
