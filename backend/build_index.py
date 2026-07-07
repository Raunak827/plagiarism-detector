import faiss
import numpy as np
import psycopg2
from psycopg2 import extras
import hashlib
import uuid
from sentence_transformers import SentenceTransformer
from ingestion import extract_and_chunk_pdf  # From the previous script
import os

# 1. Initialization
DB_PARAMS = {
    "dbname": "plagiarism_db",
    "user": "detector_admin",
    "password": "singh827",
    "host": "localhost",
    "port": "5432"
}

# all-MiniLM-L6-v2 vector dimensionality is strictly 384
DIMENSIONS = 384 

def generate_deterministic_id(doc_uuid: str, chunk_index: int) -> int:
    """
    Computes a 63-bit signed integer ID to safely bridge FAISS and PostgreSQL.
    """
    raw_string = f"{doc_uuid}_{chunk_index}"
    hash_hex = hashlib.sha256(raw_string.encode('utf-8')).hexdigest()
    # Modulo 2^63 - 1 prevents sign-bit overflow in PostgreSQL BIGINT
    return int(hash_hex, 16) % (2**63 - 1)

def setup_database():
    """Idempotent schema initialization."""
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS document_chunks (
            chunk_id BIGINT PRIMARY KEY,
            doc_uuid UUID NOT NULL,
            chunk_index INT NOT NULL,
            chunk_text TEXT NOT NULL,
            start_char INT NOT NULL,
            end_char INT NOT NULL
        );
    """)
    conn.commit()
    return conn, cur

def process_document(pdf_path: str):
    print("Loading embedding model...")
    model = SentenceTransformer('all-MiniLM-L6-v2')
    
    if os.path.exists("corpus.index"):
        print("Loading existing FAISS index...")
        faiss_index = faiss.read_index("corpus.index")
    else:
        print("Initializing new FAISS Index...")
        base_index = faiss.IndexFlatL2(DIMENSIONS)
        faiss_index = faiss.IndexIDMap(base_index)
    
    conn, cur = setup_database()
    
    # Generate a deterministic UUID based on the file name/path
    doc_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, pdf_path))
    
    print(f"Extracting chunks from {pdf_path}...")
    
    # --- FIXED EXTRACTION BLOCK ---
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()
    
    extraction_data = extract_and_chunk_pdf(file_bytes)
    chunks = extraction_data["chunks"]
    # ------------------------------
    
    if not chunks:
        print("No text extracted.")
        return

    # Prepare batch data
    texts = [c["chunk_text"] for c in chunks]
    
    print(f"Computing embeddings for {len(texts)} chunks...")
    # truncate=True ensures chunks exceeding 256 sub-word tokens do not crash the model
    embeddings = model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
    
    vector_ids = np.zeros(len(chunks), dtype=np.int64)
    db_records = []
    
    print("Mapping IDs and executing dual-write...")
    for i, chunk in enumerate(chunks):
        chunk_id = generate_deterministic_id(doc_uuid, chunk["chunk_index"])
        vector_ids[i] = chunk_id
        
        db_records.append((
            chunk_id, 
            doc_uuid, 
            chunk["chunk_index"], 
            chunk["chunk_text"], 
            chunk["start_char"], 
            chunk["end_char"]
        ))
    
    try:
        # 1. Write to PostgreSQL
        extras.execute_values(
            cur,
            """
            INSERT INTO document_chunks 
            (chunk_id, doc_uuid, chunk_index, chunk_text, start_char, end_char) 
            VALUES %s
            ON CONFLICT (chunk_id) DO NOTHING;
            """,
            db_records
        )
        conn.commit()
        
        # 2. Write to FAISS
        faiss_index.add_with_ids(embeddings, vector_ids)
        faiss.write_index(faiss_index, "corpus.index")
        
        print("Ingestion complete. State synchronized.")
        
    except Exception as e:
        conn.rollback()
        print(f"Transaction failed. State preserved. Error: {e}")
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    # Test execution
    process_document("sample_paper.pdf")