# Stage 1: Build frontend
FROM node:22-alpine AS frontend-build

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Runtime
FROM python:3.11-slim

WORKDIR /app

ARG VAULT_LIB_PAT

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 \
    libcairo2 libffi-dev libgobject-2.0-0 \
    fonts-dejavu-core fonts-liberation \
    ffmpeg libsndfile1 unzip curl git && \
    curl -sL https://github.com/vgmstream/vgmstream/releases/download/r2168/vgmstream-linux.zip -o /tmp/vgmstream.zip && \
    unzip /tmp/vgmstream.zip -d /usr/local/bin/ && \
    chmod +x /usr/local/bin/vgmstream-cli && \
    rm /tmp/vgmstream.zip && \
    rm -rf /var/lib/apt/lists/*

COPY Deployments/requirements.txt .
RUN pip install --no-cache-dir curl_cffi feedparser msal && \
    if [ -n "${VAULT_LIB_PAT}" ]; then \
        git config --global url."https://${VAULT_LIB_PAT}@github.com/".insteadOf "https://github.com/" \
        && pip install --no-cache-dir -r requirements.txt \
        && git config --global --remove-section url."https://${VAULT_LIB_PAT}@github.com/"; \
    else \
        pip install --no-cache-dir -r requirements.txt || \
        pip install --no-cache-dir $(grep -v 'hunter-vault' requirements.txt); \
    fi

RUN pip install --no-cache-dir torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir "tensorflow-cpu<2.16" && \
    printf "torch\ntorchaudio\ntransformers<4.45\nnumpy<2\n" > /tmp/cpu-constraints.txt && \
    pip install --no-cache-dir -c /tmp/cpu-constraints.txt TTS && \
    pip install --no-cache-dir --no-deps booknlp && \
    pip install --no-cache-dir --no-deps demucs && \
    pip install --no-cache-dir -c /tmp/cpu-constraints.txt dora-search einops julius lameenc openunmix sphn && \
    pip install --no-cache-dir "transformers>=4.33,<4.45" "numpy<2" "pandas<2" && \
    pip install --no-cache-dir spacy tokenizers huggingface-hub safetensors && \
    python -m spacy download en_core_web_sm && \
    rm /tmp/cpu-constraints.txt && \
    python -c "from booknlp.booknlp import BookNLP; BookNLP('en', {'pipeline': 'entity,quote'})" || true

COPY backend/ ./backend/
COPY alembic/ ./alembic/
COPY alembic.ini .
COPY pyproject.toml .
COPY --from=frontend-build /app/frontend/build ./frontend/build

RUN useradd --create-home appuser && \
    mkdir -p /app/data /app/logs && \
    chown -R appuser:appuser /app

USER appuser

ENV PYTHONPATH=/app
ENV COQUI_TOS_AGREED=1
ENV TORCH_FORCE_WEIGHTS_ONLY_LOAD=0

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
