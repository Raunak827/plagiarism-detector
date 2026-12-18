"""Fetch the two pinned MiniLM assets at image build time."""
import hashlib
from pathlib import Path
import time
from urllib.request import urlopen

BASE = ("https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/"
        "resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/")
FILES = {
    "onnx/model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}

if __name__ == "__main__":
    for name, digest in FILES.items():
        for attempt in range(3):
            try:
                with urlopen(BASE + name, timeout=180) as response:
                    content = response.read()
                if hashlib.sha256(content).hexdigest() != digest:
                    raise ValueError("Model checksum mismatch")
                Path(Path(name).name).write_bytes(content)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(3)
