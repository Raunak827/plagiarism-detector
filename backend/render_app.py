"""Single-service Render demo with a read-only, in-memory reference corpus."""
from contextlib import asynccontextmanager
from uuid import NAMESPACE_URL, uuid5

from fastapi import FastAPI
from hosted_auth import install
from fastapi.staticfiles import StaticFiles
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from config import ROOT
from ingestion import extract_and_chunk_pdf
from main import app, review_client


class MiniLM:
    def __init__(self):
        self.tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(ROOT / "model_quint8_avx2.onnx"),
                                            options, providers=["CPUExecutionProvider"])

    def encode(self, texts, *, convert_to_numpy=True, normalize_embeddings=True):
        # One passage at a time keeps peak memory bounded on a 512 MB instance.
        vectors = []
        for text in texts:
            tokens = self.tokenizer.encode(text)
            inputs = {"input_ids": [tokens.ids], "attention_mask": [tokens.attention_mask],
                      "token_type_ids": [tokens.type_ids]}
            hidden = self.session.run(None, {k: np.asarray(v, dtype=np.int64)
                                             for k, v in inputs.items()})[0]
            vector = hidden[0].mean(axis=0)
            vectors.append(vector / max(float(np.linalg.norm(vector)), 1e-12))
        return np.stack(vectors)


class SampleCorpus:
    def __init__(self, model):
        path = ROOT / "sample_paper.pdf"
        self.doc = str(uuid5(NAMESPACE_URL, path.name))
        self.texts = [c["chunk_text"] for c in extract_and_chunk_pdf(path.read_bytes())["chunks"]]
        self.vectors = model.encode(self.texts)

    def search(self, vectors):
        hits = []
        for vector in vectors:
            distances = ((self.vectors - vector) ** 2).sum(axis=1)
            i = int(np.argmin(distances))
            hits.append((float(distances[i]), self.doc, self.texts[i]))
        return hits


@asynccontextmanager
async def startup(site):
    app.state.model = MiniLM()
    app.state.corpus = SampleCorpus(app.state.model)
    async with review_client(app):
        yield


site = FastAPI(lifespan=startup, docs_url=None, redoc_url=None, openapi_url=None)


install(site)


@site.get("/api/health")
def health():
    return {"status": "ready", "gemini_configured": app.state.client is not None}


site.mount("/api", app)
site.mount("/", StaticFiles(directory=ROOT / "dist", html=True))
