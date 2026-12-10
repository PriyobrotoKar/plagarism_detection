# CPU inference image for the API and the Celery worker (codeplag CLI included).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/hf CODEPLAG_STORAGE_DIR=/data CODEPLAG_MODELS_DIR=/app/models

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
# CPU-only torch keeps the image ~1.5 GB smaller than the default CUDA build.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install ".[parse,ml,semantic,api]"
COPY backend ./backend
# Trained models are mounted at /app/models (see docker-compose.yml); without them the API falls back to
# pre-trained UniXcoder (downloaded on first use into HF_HOME) and the uncalibrated heuristic fusion.
RUN mkdir -p /app/models /data && useradd --create-home --uid 1000 codeplag && chown -R codeplag /app /data
USER codeplag
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
