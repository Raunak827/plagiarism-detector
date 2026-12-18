import pymupdf as fitz
import spacy

nlp = spacy.blank("en")
nlp.add_pipe("sentencizer")


class InvalidPDF(ValueError):
    pass


def extract_and_chunk_pdf(file_bytes: bytes, max_tokens=150, overlap_sentences=1):
    if not file_bytes.startswith(b"%PDF-"):
        raise InvalidPDF("Missing PDF header.")
    pages = []
    size = 0
    try:
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            if not doc.is_pdf or doc.needs_pass or doc.is_repaired:
                raise InvalidPDF("Upload a valid, unencrypted PDF.")
            if len(doc) > 100:
                raise InvalidPDF("PDF exceeds 100 pages.")
            for page in doc:
                text = page.get_text("text")
                size += len(text)
                if size > 200_000:
                    raise InvalidPDF("PDF exceeds 200,000 extracted characters.")
                pages.append(text)
    except InvalidPDF:
        raise
    except (RuntimeError, ValueError, fitz.FileDataError) as exc:
        raise InvalidPDF("The PDF could not be read.") from exc

    raw = "\n".join(pages)
    if not raw.strip():
        raise InvalidPDF("No extractable text found. Try a searchable PDF.")
    chunks = []
    offset = 0
    for page in pages:
        if page.strip():
            for left, right in page_spans(page, max_tokens, overlap_sentences):
                if page[left:right].strip():
                    chunks.append(dict(chunk_index=len(chunks), start_char=offset + left,
                                       end_char=offset + right, chunk_text=page[left:right]))
        offset += len(page) + 1
    if not chunks:
        raise InvalidPDF("No readable passages found.")
    return {"raw_text": raw, "chunks": chunks}


def page_spans(page, max_tokens, overlap_sentences):
    sentences = list(nlp(page).sents)
    start = 0
    count = 0
    for i, sent in enumerate(sentences):
        count += len(sent)
        if count < max_tokens and i + 1 < len(sentences):
            continue
        yield sentences[start].start_char, sent.end_char
        start = max(start + 1, i + 1 - overlap_sentences)
        count = sum(len(s) for s in sentences[start:i + 1])
