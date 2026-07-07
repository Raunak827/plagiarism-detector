import fitz  # PyMuPDF
import spacy
from typing import List, Dict, Any

# Load the English NLP model into RAM once
nlp = spacy.load("en_core_web_sm")

def extract_and_chunk_pdf(
    file_bytes: bytes, 
    max_tokens: int = 150, 
    overlap_sentences: int = 1
) -> Dict[str, Any]:
    """
    Extracts text and chunks by semantic sentence boundaries using spaCy,
    preserving absolute character offsets for React DOM reconstruction.
    """
    
    # 1. Bypass Disk I/O
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    raw_text = ""
    for page in doc:
        raw_text += page.get_text("text") 
    doc.close()

    # 2. Parse text through NLP pipeline to identify true sentence boundaries
    spacy_doc = nlp(raw_text)
    sentences = list(spacy_doc.sents)
    
    chunks = []
    current_chunk_sents = []
    current_token_count = 0
    
    # 3. Accumulate complete sentences into semantic chunks
    for sent in sentences:
        current_chunk_sents.append(sent)
        current_token_count += len(sent) # len() on a spaCy span returns token count
        
        if current_token_count >= max_tokens:
            start_char = current_chunk_sents[0].start_char
            end_char = current_chunk_sents[-1].end_char
            
            chunks.append({
                "chunk_index": len(chunks),
                "start_char": start_char,
                "end_char": end_char,
                "chunk_text": raw_text[start_char:end_char]
            })
            
            # Implement semantic overlap: retain the last N sentences for context continuity
            current_chunk_sents = current_chunk_sents[-overlap_sentences:]
            current_token_count = sum(len(s) for s in current_chunk_sents)

    # 4. Flush any remaining sentences into a final chunk
    if current_chunk_sents and current_token_count > 0:
        start_char = current_chunk_sents[0].start_char
        end_char = current_chunk_sents[-1].end_char
        chunks.append({
            "chunk_index": len(chunks),
            "start_char": start_char,
            "end_char": end_char,
            "chunk_text": raw_text[start_char:end_char]
        })
        
    return {
        "raw_text": raw_text,
        "chunks": chunks
    }