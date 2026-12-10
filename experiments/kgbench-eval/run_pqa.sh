#!/bin/bash
# usage: run_pqa.sh LIB OUTDIR [SHARDS] [SLURM_JOB]
# PaperQA2 agent on the GPU of a running Slurm job (default 12195); the Claude gateway runs on the same node, port 4199.
# The MiniLM embedding runs on cuda there, never on a CPU. PaperQA2 reads LIB/public only (pqa_data, questions.jsonl).
# From runs/kgbench/heldout_eval/scripts/run_pqa.sh; the repo is found from this file's place.
set -e
R=$(cd "$(dirname "$0")/../.." && pwd)
LIB=$(realpath "$1"); OUT=$(realpath -m "$2"); SH=${3:-4}; JOB=${4:-12195}; mkdir -p "$OUT"
cat > "$OUT/node.sh" <<NODE
#!/bin/bash
export HF_HUB_OFFLINE=1 LITELLM_BASE_URL=http://127.0.0.1:4199/v1 LITELLM_MASTER_KEY=none
cd $R/backend && uv run --no-sync python -m evqa.claude_gateway --port 4199 --parallel 8 > $OUT/gateway.log 2>&1 &
GW=\$!
sleep 8
cd $R/baselines
python3 - <<'PY'
import json
qs=[l for l in open("$LIB/public/questions.jsonl") if l.strip()]
for i in range($SH): open("$OUT/q%d.jsonl"%i,"w").writelines(qs[i::$SH])
PY
S='{"model":"claude-haiku-5-5","embedding":"st-multi-qa-MiniLM-L6-cos-v1","embedding_config":{"device":"cuda"},"agent_max_timesteps":50,"agent_type":"ToolSelector"}'
PIDS=""
for i in \$(seq 0 $((SH-1))); do
  uv run --no-sync python -m thesis_baselines run --system paperqa2-agent --questions $OUT/q\$i.jsonl --papers $LIB/public/pqa_data --out $OUT/shard\$i --settings "\$S" > $OUT/run-\$i.log 2>&1 &
  PIDS="\$PIDS \$!"
done
wait \$PIDS || true
kill \$GW
NODE
chmod +x "$OUT/node.sh"
srun --jobid=$JOB --overlap --cpu-bind=none -n1 -c8 bash "$OUT/node.sh"
