# Stage 1: Build frontend
FROM node:22-alpine AS frontend-build

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Runtime
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 \
    libcairo2 libffi-dev libgobject-2.0-0 \
    fonts-dejavu-core fonts-liberation && \
    rm -rf /var/lib/apt/lists/*

COPY Deployments/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir tensorflow-cpu && \
    pip install --no-cache-dir --no-deps booknlp && \
    pip install --no-cache-dir spacy transformers tokenizers huggingface-hub safetensors && \
    python -m spacy download en_core_web_sm && \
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

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
