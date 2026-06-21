# Stage 1: Build the React frontend
FROM node:20-slim AS frontend-builder

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install

COPY frontend/ ./
RUN npm run build

# Stage 2: Python runtime dependencies shared by production and test
FROM python:3.11-slim AS python-base

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 3: Test target — includes dev dependencies and runs pytest by default
FROM python-base AS test

COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY . .

CMD ["pytest"]

# Stage 4: Production target
FROM python-base AS production

# Pre-download the local Whisper model before copying the full source code.
# This keeps the model layer cached when only application code changes.
# Piper voices (if used) are fetched on demand.
# Values match the defaults in src/config/constants.py.
RUN python - <<PY
from faster_whisper import WhisperModel
WhisperModel("small", device="cpu", compute_type="int8")
PY

COPY . .

# Bring the built frontend into the image, overriding any local dist/.
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
