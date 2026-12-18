import hashlib
import os
import sys
from contextlib import closing
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

import faiss
import numpy as np
import psycopg2
from psycopg2.extras import execute_values

from config import MAX_BYTES, ROOT, db_params
from ingestion import extract_and_chunk_pdf


def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(os.getenv("MINILM_PATH") or "sentence-transformers/all-MiniLM-L6-v2")


def encode(model, texts):
    return model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)


def publish(conn, model, documents):
    """Replace changed chunks and publish the matching FAISS snapshot atomically."""
    with conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(834013)")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS document_chunks (
                chunk_id BIGINT PRIMARY KEY, doc_uuid UUID NOT NULL,
                chunk_index INT NOT NULL, chunk_text TEXT NOT NULL,
                start_char INT NOT NULL, end_char INT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS corpus_snapshot (
                singleton BOOLEAN PRIMARY KEY CHECK (singleton),
                revision UUID NOT NULL, payload BYTEA NOT NULL
            );
        """)
        for doc_id, chunks in documents.items():
            cur.execute("DELETE FROM document_chunks WHERE doc_uuid = %s", (doc_id,))
            rows = []
            for c in chunks:
                key = f"{doc_id}_{c['chunk_index']}".encode()
                chunk_id = int(hashlib.sha256(key).hexdigest(), 16) % (2**63 - 1)
                rows.append((chunk_id, doc_id, c["chunk_index"], c["chunk_text"],
                             c["start_char"], c["end_char"]))
            execute_values(cur, """
                INSERT INTO document_chunks
                (chunk_id, doc_uuid, chunk_index, chunk_text, start_char, end_char)
                VALUES %s
            """, rows)
        cur.execute("SELECT chunk_id, chunk_text FROM document_chunks ORDER BY chunk_id")
        rows = cur.fetchall()
        if not rows:
            raise ValueError("Corpus is empty")
        index = faiss.IndexIDMap(faiss.IndexFlatL2(384))
        vectors = encode(model, [text for _, text in rows])
        index.add_with_ids(vectors, np.array([key for key, _ in rows], dtype="int64"))
        cur.execute("""
            INSERT INTO corpus_snapshot VALUES (TRUE, %s, %s)
            ON CONFLICT (singleton) DO UPDATE
            SET revision = excluded.revision, payload = excluded.payload
        """, (str(uuid4()), faiss.serialize_index(index).tobytes()))


def build(paths):
    documents = {}
    for path in paths:
        with path.open("rb") as src:
            data = src.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError(f"{path.name} exceeds MAX_PDF_MB")
        doc_id = str(uuid5(NAMESPACE_URL, path.name))
        if doc_id in documents:
            raise ValueError("Use distinct filenames for corpus documents")
        documents[doc_id] = extract_and_chunk_pdf(data)["chunks"]
    model = load_model()
    with closing(psycopg2.connect(**db_params())) as conn:
        publish(conn, model, documents)
    print("Published corpus snapshot.")


if __name__ == "__main__":
    build([Path(p) for p in sys.argv[1:]] or [ROOT / "sample_paper.pdf"])
