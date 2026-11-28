FROM python:3.12-slim

WORKDIR /app

# Install system dependencies including Tesseract OCR and Poppler utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    tesseract-ocr \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Create non-root application user and persistent storage directories
RUN useradd -m -u 10001 -s /bin/bash appuser && \
    mkdir -p /app/data /app/uploads /app/chroma_db && \
    chown -R appuser:appuser /app

# Copy dependency requirements and install CPU-only PyTorch with explicit build constraint
COPY requirements.txt .
RUN pip install --no-cache-dir torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu && \
    echo "torch==2.15.0+cpu" > /tmp/constraints.txt && \
    pip install --no-cache-dir -c /tmp/constraints.txt -r requirements.txt && \
    rm -f /tmp/constraints.txt

# Copy backend application source
COPY . .
RUN chown -R appuser:appuser /app

# Run as non-privileged user for container security
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

