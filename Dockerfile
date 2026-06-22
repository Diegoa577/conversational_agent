FROM node:20-slim AS frontend-builder

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install

COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS python-base

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/app \
    NUMBA_CACHE_DIR=/tmp/numba_cache

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG USER_ID=1000
ARG GROUP_ID=1000
RUN groupadd --gid ${GROUP_ID} appuser && \
    useradd --uid ${USER_ID} --gid appuser --home-dir /app --no-create-home --shell /bin/false appuser && \
    mkdir -p /app/data && \
    chown -R appuser:appuser /app

FROM python-base AS test

COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY --chown=appuser:appuser . .

USER appuser

CMD ["pytest"]

FROM python-base AS production

USER appuser

# Pre-download the local Whisper model before copying the full source code.
# This keeps the model layer cached when only application code changes.
# Piper voices (if used) are fetched on demand.
# Values match the defaults in src/config/constants.py.
RUN python - <<PY
from faster_whisper import WhisperModel
WhisperModel("small", device="cpu", compute_type="int8")
PY

# Pre-download the sentence-transformers embedding model used by RAG.
# Required so the production container can run with a read-only root filesystem.
RUN python - <<PY
from sentence_transformers import SentenceTransformer
SentenceTransformer("paraphrase-multilingual-mpnet-base-v2")
PY

COPY --chown=appuser:appuser . .
COPY --from=frontend-builder --chown=appuser:appuser /app/frontend/dist ./frontend/dist

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
