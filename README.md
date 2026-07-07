<div align="center">

# 🧠 Semantic Plagiarism Engine

### Detecting **ideas**, not just **words**

*A two-stage semantic plagiarism detection pipeline powered by vector embeddings, FAISS, and Large Language Models.*

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-336791)
![FAISS](https://img.shields.io/badge/FAISS-Vector_Search-orange)
![Gemini](https://img.shields.io/badge/Google-Gemini_2.0_Flash-purple)

</div>

---

# 📖 Overview

Traditional plagiarism detectors rely on **lexical similarity**—matching words, phrases, or n-grams.

This project takes a completely different approach.

Instead of comparing text, it compares **meaning**.

Every sentence is converted into a high-dimensional embedding vector. Similar ideas occupy nearby regions in vector space, allowing the engine to detect plagiarism even when **every original word has been replaced**.

---

# 🚨 Why Traditional Detectors Fail

Modern plagiarism is rarely copy-paste.

Instead, it usually involves techniques like:

- 🔄 Synonym substitution
- 🔁 Active ↔ Passive voice conversion
- 🌍 Translation to another language and back
- ✂️ Sentence restructuring
- 📝 Heavy paraphrasing

Lexical detectors fail because they search for identical words.

This engine searches for **semantic similarity**.

---

# ⚙️ Pipeline Architecture

```text
                 PDF Upload
                      │
                      ▼
        ┌─────────────────────────┐
        │  spaCy + PyMuPDF        │
        │ Sentence Segmentation   │
        └────────────┬────────────┘
                     │
                     ▼
       Sentence Transformer Encoder
      (all-MiniLM-L6-v2 Embeddings)
                     │
                     ▼
          FAISS Vector Search Index
                     │
       ┌─────────────┴─────────────┐
       │                           │
   L2 < 0.6                  0.6 ≤ L2 ≤ 1.2
       │                           │
       ▼                           ▼
Direct Plagiarism         Gemini 2.0 Flash
                           Semantic Judge
                                   │
                                   ▼
                        Final Boolean Decision
```

---

# 🏗 Technology Stack

| Component | Technology |
|------------|------------|
| Backend | FastAPI |
| Frontend | React + Vite |
| Database | PostgreSQL |
| Embeddings | Sentence Transformers |
| Vector Search | FAISS |
| NLP | spaCy |
| PDF Parsing | PyMuPDF |
| LLM | Google Gemini 2.0 Flash |

---

# 🚀 Quick Start

## 1️⃣ Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL
- Gemini API Key

---

## 2️⃣ Create Database

```bash
sudo -u postgres psql -c "CREATE DATABASE plagiarism_db;"
sudo -u postgres psql -c "CREATE USER detector_admin WITH PASSWORD 'your_password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE plagiarism_db TO detector_admin;"
```

---

## 3️⃣ Backend Setup

```bash
cd backend

python -m venv venv

source venv/bin/activate

pip install fastapi uvicorn sentence-transformers \
faiss-cpu psycopg2-binary spacy google-genai \
python-dotenv pymupdf pydantic python-multipart

python -m spacy download en_core_web_sm

echo 'GEMINI_API_KEY="your_api_key"' > .env
```

---

## 4️⃣ Build the Vector Database

```bash
python build_index.py
```

This ingests your baseline documents and creates:

- PostgreSQL metadata
- FAISS vector index

---

## 5️⃣ Start Backend

```bash
cd backend

source venv/bin/activate

uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## 6️⃣ Start Frontend

```bash
cd frontend

npm install

npm run dev
```

Open

```
http://localhost:5173
```

---

# 🧠 Detection Pipeline

## Tier 1 — Semantic Ingestion

**Tools**

- spaCy
- PyMuPDF

Instead of splitting text every *N* words, the engine performs grammatical sentence segmentation.

This preserves semantic context before embedding.

---

## Tier 2 — Fast Vector Retrieval

**Model**

```
all-MiniLM-L6-v2
```

Every sentence becomes a **384-dimensional vector**.

Similarity is measured using Euclidean distance inside a FAISS index.

| Distance | Action |
|-----------|--------|
| **L2 < 0.6** | Immediate plagiarism |
| **0.6 – 1.2** | Requires Gemini verification |
| **L2 > 1.2** | Original text |

---

## Tier 3 — LLM Arbitration

Borderline cases are sent to **Gemini 2.0 Flash**.

The model receives:

- Original chunk
- Candidate chunk

and returns a deterministic

```
TRUE
```

or

```
FALSE
```

classification.

This significantly improves detection of heavy paraphrasing.

---

# 📈 Why Use a Hybrid Approach?

Using only embeddings creates false positives.

Using only an LLM is expensive and slow.

This system combines both:

```
Embedding Search
        │
        ▼
Fast Candidate Retrieval
        │
        ▼
LLM Verification
        │
        ▼
Accurate Decision
```

The result is significantly faster than evaluating every sentence with an LLM.

---

# ⚠ Current Limitations

## Distance Thresholds

Current thresholds are heuristic.

```
L2 < 0.6
```

→ plagiarism

```
0.6 ≤ L2 ≤ 1.2
```

→ Gemini

```
L2 > 1.2
```

→ original

These values are empirical rather than mathematically guaranteed.

### False Positives

Common academic phrases such as

> "The results indicate a statistically significant correlation."

often cluster closely in embedding space.

---

### False Negatives

Highly compressed summaries may shift far enough in vector space to escape detection.

---

## Synchronous API Calls

Gemini requests execute sequentially.

Large documents containing many borderline matches will:

- hit rate limits
- increase latency
- block FastAPI workers

---

## Long Sentence Fragmentation

Extremely long run-on sentences can exceed the embedding model's effective token window.

---

# 🚀 Production Readiness

> **This project is an MVP prototype—not production infrastructure.**

Current architecture is suitable for experimentation and research, but not concurrent public deployment.

### Required Improvements

- Redis Queue
- Celery / RQ Workers
- Docker Compose
- PgBouncer
- Persistent FAISS Storage
- S3 Backups
- Async Background Processing
- Horizontal Scaling

---

# 📂 Project Structure

```text
Semantic-Plagiarism-Engine
│
│   ├── main.py
│   ├── build_index.py
│   ├── ingestion.py
│   ├── download_model.py
│   ├── generate_test_pdf.py
│   ├── requirements.txt
│   ├── .env
│   ├── sample_paper.pdf
│   └── ...
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   └── ...
│
├── README.md
└── .gitignore
```

---

# 💡 Future Improvements

- [ ] Cross-document plagiarism graphs
- [ ] Batch asynchronous inference
- [ ] PDF report generation
- [ ] Citation-aware plagiarism scoring
- [ ] Semantic heatmap visualization
- [ ] Multi-language embeddings
- [ ] Docker deployment
- [ ] CI/CD pipeline
- [ ] Kubernetes support

---

# 📜 License

This project is intended for educational and research purposes.

---

<div align="center">

### ⭐ If you found this project useful, consider giving it a star!

</div>