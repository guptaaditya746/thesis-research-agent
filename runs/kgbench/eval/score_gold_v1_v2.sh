#!/bin/bash
# Same answers, same judge (sentence-windows-v3, CPU), gold fixes v1 vs v2: the only change is the gold.
set -e
R=/mnt/ceph/storage/data-tmp/2026/xepi3167/thesis/thesis-research-agent; E=$R/runs/kgbench/eval; O=$E/full_global_gold
mkdir -p $O; cd $R/services/thesis-scorer; export HF_HUB_OFFLINE=1
for v in N_auto N_llm-protocol pqa N_auto.cited N_llm-protocol.cited; do
  for g in v1 v2; do
    F=$R/runs/kgbench/validation/gold_fixes.json; [ $g = v1 ] && F=$R/runs/kgbench/validation/gold_fixes.v1.json
    [ -f $O/score_${v}_gold$g.json ] || .venv/bin/python $R/experiments/kgbench-eval/score_global.py $R/runs/kgbench $E/full_global/in_$v $O/score_${v}_gold$g.json $F 2>&1 | grep -v -i "warn\|indices"
  done
done
