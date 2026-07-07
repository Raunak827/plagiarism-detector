from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager
from sentence_transformers import SentenceTransformer
import faiss
import psycopg2
from psycopg2.extras import RealDictCursor
import numpy as np
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

from ingestion import extract_and_chunk_pdf

# 1. Load variables from .env into the OS environment
load_dotenv() 

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your .env file.")

# 2. Initialize the modern SDK Client
client = genai.Client(api_key=api_key)

def evaluate_edge_case(source_text: str, target_text: str) -> bool:
    """Zero-shot LLM arbitration for ambiguous vector matches."""
    prompt = f"""
    You are a strict academic semantic plagiarism detector.
    Analyze the following two text snippets. Does the Target Text structurally, logically, or semantically plagiarize the Source Text through deep paraphrasing, sentence reordering, or synonym substitution? 
    Ignore minor topical overlaps or common academic boilerplate.
    
    Source Text: {source_text}
    Target Text: {target_text}
    
    Respond strictly with the word "true" if it is plagiarism, or "false" if it is independent text. Do not output any other characters.
    """
    try:
        # 3. Execute request using the updated client.models syntax
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.0
            )
        )
        return response.text.strip().lower() == "true"
    except Exception as e:
        print(f"LLM Arbitration Failed: {e}")
        return False # Fail open to prevent pipeline crashes
# --- Database & App State (Identical to previous) ---
DB_PARAMS = {
    "dbname": "plagiarism_db", "user": "detector_admin",
    "password": "singh827", "host": "localhost", "port": "5432"
}
app_state = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Loading SentenceTransformer...")
    app_state["model"] = SentenceTransformer('all-MiniLM-L6-v2')
    print("Loading FAISS Index...")
    app_state["faiss_index"] = faiss.read_index("corpus.index")
    print("Establishing PostgreSQL connection pool...")
    app_state["db_conn"] = psycopg2.connect(**DB_PARAMS, cursor_factory=RealDictCursor)
    yield
    app_state["db_conn"].close()
    app_state.clear()

app = FastAPI(title="Semantic Plagiarism API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.post("/analyze")
def analyze_document(file: UploadFile = File(...)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Strictly PDF files are supported.")
        
    try:
        file_bytes = file.file.read()
        
        # 1. Semantic Chunking
        extraction_data = extract_and_chunk_pdf(file_bytes, max_tokens=150)
        chunks = extraction_data["chunks"]
        raw_text = extraction_data["raw_text"]
        
        if not chunks:
            raise HTTPException(status_code=400, detail="No extractable text found in PDF.")
            
        # 2. Vectorization
        chunk_texts = [c["chunk_text"] for c in chunks]
        query_vectors = app_state["model"].encode(chunk_texts, convert_to_numpy=True, normalize_embeddings=True)
        
        # 3. FAISS Retrieval
        D, I = app_state["faiss_index"].search(query_vectors, k=1)
        valid_ids = list(set([int(idx) for row in I for idx in row if idx != -1]))
        
        result_map = {}
        if valid_ids:
            cursor = app_state["db_conn"].cursor()
            cursor.execute("SELECT chunk_id, doc_uuid, chunk_text FROM document_chunks WHERE chunk_id = ANY(%s)", (valid_ids,))
            result_map = {row['chunk_id']: row for row in cursor.fetchall()}
            cursor.close()

        # 4. Arbitration Engine
        DEFINITE_MATCH_THRESHOLD = 0.6
        AMBIGUITY_THRESHOLD = 1.2
        analyzed_chunks = []
        
        for idx, original_chunk in enumerate(chunks):
            matched_id = int(I[idx][0])
            distance = float(D[idx][0])
            
            analysis = {**original_chunk, "is_plagiarized": False, "matched_source": None}
            
            if matched_id != -1 and matched_id in result_map:
                source_text = result_map[matched_id]["chunk_text"]
                target_text = original_chunk["chunk_text"]
                
                # Routing Logic
                if distance <= DEFINITE_MATCH_THRESHOLD:
                    analysis["is_plagiarized"] = True
                elif distance <= AMBIGUITY_THRESHOLD:
                    print(f"Edge case detected (L2: {distance:.2f}). Routing to Gemini...")
                    analysis["is_plagiarized"] = evaluate_edge_case(source_text, target_text)
                
                if analysis["is_plagiarized"]:
                    analysis["matched_source"] = {
                        "doc_uuid": result_map[matched_id]["doc_uuid"],
                        "text": source_text,
                        "l2_distance": distance
                    }
                    
            analyzed_chunks.append(analysis)
            
        return {
            "status": "Analysis Complete",
            "total_chunks": len(chunks),
            "raw_text": raw_text,
            "results": analyzed_chunks
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")
    finally:
        file.file.close()