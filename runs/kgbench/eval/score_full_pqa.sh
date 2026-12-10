#!/bin/bash
set -e
R=/mnt/ceph/storage/data-tmp/current/xepi3167/thesis/thesis-research-agent; E=$R/runs/kgbench/eval; L=$R/runs/kgbench/heldout_eval/full/lib
python3 $R/experiments/kgbench-eval/adapt_pqa.py $L $R/runs/kgbench/heldout_eval/full/pqa/answers ALL $E/full_global/in_pqa --global
cd $R/services/thesis-scorer; export HF_HUB_OFFLINE=1
uv run --no-sync python $R/experiments/kgbench-eval/score_global.py $R/runs/kgbench $E/full_global/in_pqa $E/full_global/score_pqa.json 2>&1 | grep -v -i "warn\|indices"
