FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* && useradd -m app
WORKDIR /app
ENV PIP_DEFAULT_TIMEOUT=240 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN --mount=type=cache,target=/root/.cache/pip pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
USER app
COPY download_model.py .
RUN HF_HUB_DOWNLOAD_TIMEOUT=240 HF_HUB_DISABLE_XET=1 python download_model.py
ENV HF_HUB_OFFLINE=1
COPY config.py ingestion.py build_index.py main.py sample_paper.pdf ./
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
