FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app \
    HF_HOME=/cache/huggingface

WORKDIR /app

# Minimal runtime system packages for ML/SSL certificates
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Dependency layer caching (install CPU-only PyTorch wheels first so Linux builds
# satisfy rag-chatbot/requirements.txt without downloading ~2.5 GB of CUDA libraries)
COPY rag-chatbot/requirements.txt /app/rag-chatbot/requirements.txt
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --default-timeout=120 --retries=5 \
        --index-url https://download.pytorch.org/whl/cpu \
        torch==2.2.2+cpu torchvision==0.17.2+cpu \
    && pip install --no-cache-dir --default-timeout=120 --retries=5 \
        -r /app/backend/requirements.txt

# Copy application source (protected by root .dockerignore)
COPY backend /app/backend
COPY rag-chatbot /app/rag-chatbot

# Create dedicated non-root user and writable persistent/cache paths
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /app/backend/data /app/backend/storage/private /app/rag-chatbot/chroma_db /cache/huggingface \
    && chown -R appuser:appuser /app /cache/huggingface

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=5)"]

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
