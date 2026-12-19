# Semantic PDF comparison

[**Live Demo**](https://raunak-plagiarism-detector-8ajk.onrender.com/) · Sign-in required. See [hosted access and daily limits](RENDER.md#google-sign-in-and-daily-limits).

Compare an English PDF with a collection of indexed documents. The report highlights similar passages, shows their closest sources, and lists passages that still need review. It searches only the local corpus. It does not search the web, check citations, or establish authorship.

![Local comparison of the example PDF with its indexed source](docs/comparison.png)

## Restore the full project

The default branch, `main`, contains the full project. The separate `codex/render-free` branch runs the password-protected hosted demo.

```sh
git clone https://github.com/Raunak827/plagiarism-detector.git
cd plagiarism-detector
```

Choose either the Linux launcher below or [Docker Compose](#alternative-setup-with-docker-compose). Both start with the bundled sample. Packages, model weights, database files and real credentials are excluded from Git. Allow several GB for dependencies and internet access for the first setup. To rebuild a larger collection, index your own reference PDFs again.

### Optional Gemini review

On a fresh checkout, create the private configuration file before starting the app. Skip this step for the Linux launcher if you only want local comparisons.

```sh
umask 077
cp -n .env.example .env
```

Edit `.env` in a local editor. For Gemini review, set `GEMINI_API_KEY` using [Google AI Studio](https://aistudio.google.com/apikey). For Compose, also set a unique `POSTGRES_PASSWORD` before the first launch. Keep the template unchanged. Never put keys in frontend variables. After edits, restart the Linux launcher or run `docker compose up -d` again.

### Hosted version

See [RENDER.md](RENDER.md) for the free-tier service, login, model and deployment instructions. This repository's `render.yaml` targets `codex/render-free`. The hosted demo uses the bundled corpus, a 5 MiB limit and separate credentials in Render. Local changes and local shutdown do not affect it.

## Run locally on Linux

The local launcher uses a private PostgreSQL directory under `.local/postgres`, a Unix socket and a single web server on loopback. No database account or Gemini key is needed. Use Python 3.12, uv and Node.js 24.

```sh
uv venv --python 3.12 .venv
uv pip install --torch-backend cpu -r backend/requirements-local.txt
(cd frontend && npm ci && npm run build)
.venv/bin/python backend/local.py
```

Open [the app](http://127.0.0.1:5173) or [API documentation](http://127.0.0.1:5173/api/docs). The first launch downloads MiniLM if needed and indexes [the sample paper](backend/sample_paper.pdf). Stop with Ctrl+C. For subsequent launches, run just the last command. Rebuild the frontend after changing it. The combined launcher expects the default `/api` frontend path.

### Try a comparison

1. Upload `backend/sample_paper.pdf` to compare it with itself. The matching passage should have squared distance near zero.
2. Run `.venv/bin/python backend/generate_test_pdf.py` and upload `backend/mixed_results_test.pdf`. Its pages contain a copy of the source, a paraphrase, and a passage about Mars.
3. Inspect the highlighted passages and their sources. A high similarity score can come from a quotation, shared terminology or a properly attributed passage. **Semantic similarity alone is not proof of plagiarism.** An unmarked passage can still have an unindexed source.

The screenshot shows a run with Gemini disabled and only the bundled paper indexed. The last line of the bundled source is clipped in the original PDF, so the first passage reproduces its extracted text.

| Example page | Squared L2 distance reported | Result |
| --- | --- | --- |
| Copied abstract | 0.000 | Match |
| Reworded abstract | 0.508 | Match |
| Mars rover | Outside the review range | No match flagged |

To add references, run `.venv/bin/python backend/local.py path/to/reference.pdf`. Uploading a PDF in the browser only analyzes it. Indexing uses the filename as document identity. Reusing a filename replaces its chunks, even from a different directory. Use distinct names for distinct works. The collection retains other documents, including the sample.

## Configuration

Copy `.env.example` to `.env` in the project root if needed. Process variables take precedence, then the root file, then `backend/.env`. Restart after changing configuration. Keep all secrets out of Git and the browser.

| Variable | Use |
| --- | --- |
| `GEMINI_API_KEY` | Optional. Leave empty for local processing only. |
| `GEMINI_MODEL` | Defaults to [Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash#pricing), model ID `gemini-3.8-flash`. Free-tier access depends on project quotas. |
| `MAX_PDF_MB` | Default 10 MiB. Compose also limits the entire request to 11 MiB in `frontend/nginx.conf`. |
| `CORS_ORIGINS` | Comma-separated exact origins for separate web clients. Default `http://localhost:5173`. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | For Compose or an external database. Set a new unique password before initializing Compose. |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `DATABASE_URL` | Standalone backend only. A connection URL overrides individual settings. The local launcher supplies its own URL. |
| `VITE_API_URL` | Optional frontend build setting in `frontend/.env`. Defaults to `/api`. See `frontend/.env.example` for separate development servers. |

**Privacy:** With a key configured, the API sends borderline passages and corresponding source text to Google. Use only material you are authorized to share. The index stores reference text and embeddings. Treat the database and backups as sensitive. The local app has no login and can return source text. Keep it on loopback.

## Alternative setup with Docker Compose

Install Docker Engine with the Compose plugin and verify `docker compose version`. Use a fresh root `.env` with a new `POSTGRES_PASSWORD`. The bundled PostgreSQL service uses its own database and volume. Changing the environment file does not rotate a password on an existing database.

```sh
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:5173/api/health
```

Open the same local URL. To run alongside the native launcher, set `APP_PORT=5174` in the root `.env` before starting Compose and use port 5174 for the app and health check. The index job exits successfully after seeding. Only the frontend publishes a port. Nginx proxies `/api` to FastAPI. To add another PDF and then stop the stack while retaining data, use

```sh
docker compose run --rm --no-deps -v "$PWD/references:/refs:ro" index python build_index.py /refs/reference.pdf
docker compose down
```

## How analysis works

```mermaid
flowchart LR
    PDF[Reference PDFs] --> I[Indexer]
    I --> DB[(PostgreSQL chunks and FAISS snapshot)]
    UI[React upload] --> API[FastAPI]
    API --> P[PyMuPDF and spaCy]
    P --> M[MiniLM embeddings]
    M --> F[Nearest neighbor in FAISS]
    DB --> F
    F --> R[Report]
    F -->|Borderline| G[Optional Gemini review]
    G --> R
```

The parser rejects malformed, password-protected, textless or oversized PDFs and limits extraction to 100 pages and 200,000 characters. There is no OCR. A rule-based English spaCy sentencizer groups sentences within each page around 150 tokens with up to one sentence of overlap. MiniLM can truncate long sentences. Counts are passages, not percentages of unique text.

The API compares normalized 384-dimensional MiniLM vectors with the single closest indexed passage using FAISS squared L2 distance. These thresholds are heuristics and need validation on your subject area.

| Squared distance | Result |
| --- | --- |
| Up to 0.6 | Flag for review |
| Over 0.6 through 1.2 | Ask Gemini if configured |
| Over 1.2 | No close match in this collection |

At most five borderline passages per upload go to Gemini. The reviews share a 90-second budget. Each attempt has up to 40 seconds. The backend retries temporary server and connection errors once after one second. For Gemini 3.8 Flash the retry uses [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite). Custom models retry on the configured model. It does not retry quota or authentication errors. A missing key, exhausted budget, persistent failure or unexpected answer leaves the passage unverified and stops further Gemini calls for that upload. The report still includes local results.

For small local collections the indexer rebuilds the complete index and commits its serialized bytes and source rows in one PostgreSQL transaction. A writer lock serializes updates. Readers reload on revision changes in a consistent database snapshot. Failed updates preserve the previous revision. Legacy `corpus.index` files are ignored. Back up older databases before migration and reindex their PDFs to apply the new chunking rules.

## API and development

```sh
curl -fsS http://127.0.0.1:5173/api/health
curl -fsS -F file=@backend/sample_paper.pdf http://127.0.0.1:5173/api/analyze
```

`GET /health` reports readiness and whether a key is configured. It does not validate the key. `POST /analyze` accepts a multipart `file` and returns `status`, `total_chunks`, `raw_text` and `results`. Each result includes character offsets and a nullable `is_plagiarized` field. True flags similarity, false means no match was flagged, and null requires manual review. HTTP 400 indicates unreadable data, 413 a size violation, 415 an unsupported type, and 503 a busy or unavailable service.

For separate servers, configure a PostgreSQL database with schema creation privileges, then run `.venv/bin/python backend/build_index.py` and `.venv/bin/uvicorn main:app --app-dir backend`. Copy `frontend/.env.example` to `frontend/.env` and run `npm run dev` inside `frontend`. The separate API serves routes without the `/api` prefix.

## Verification

```sh
.venv/bin/python backend/local.py --test
(cd frontend && npm run lint && npm run build)
```

The local suite runs real MiniLM, PostgreSQL and FAISS checks in a temporary schema and mocks Gemini. For standalone tests use `.venv/bin/python -m pytest backend/tests` with optional `TEST_DATABASE_URL`. Without a test database the integration test skips. The manual GitHub Actions workflow builds the Compose stack and checks health, sample upload, tests and frontend quality.
