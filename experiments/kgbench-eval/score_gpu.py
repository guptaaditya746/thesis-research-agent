"""Same as `thesis-scorer score-kgbench RUN ANSWERS --out F`, but the NLI model runs on cuda when available
(MiniLM is subclassed here; thesis-scorer code is not changed; same model, revision and logic).
usage (inside the thesis-scorer env): python score_gpu.py RUN ANSWERS OUT"""
import json, sys
from pathlib import Path
from thesis_scorer import kgbench

class GpuMiniLM(kgbench.MiniLM):
    def __init__(self):
        super().__init__()
        self.dev = "cuda" if self.torch.cuda.is_available() else "cpu"
        self.model.to(self.dev)
    def pair(self, premise, hypothesis):
        if len(self.tokenizer(premise, hypothesis)["input_ids"]) > 512:
            raise ValueError("NLI pair exceeds 512 tokens")
        inputs = {k: v.to(self.dev) for k, v in self.tokenizer(premise, hypothesis, return_tensors="pt").items()}
        with self.torch.no_grad():
            probs = self.model(**inputs).logits.softmax(dim=-1)[0].tolist()
        return {self.model.config.id2label[i].lower(): v for i, v in enumerate(probs)}

run, answers, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
records = {}
for p in answers.glob("*.json"):
    r = json.loads(p.read_text())
    if isinstance(r, dict) and r.get("qid"):
        if r["qid"] in records: raise ValueError(f"Duplicate question: {r['qid']}")
        records[r["qid"]] = r
m = GpuMiniLM(); print("device", m.dev, flush=True)
res = kgbench.score(run, records, m)
out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(res, indent=2) + "\n")
print(out, res["summary"], flush=True)
