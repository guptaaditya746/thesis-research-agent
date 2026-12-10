"""The GPU MiniLM class shared by score_gpu.py and score_many.py."""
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

