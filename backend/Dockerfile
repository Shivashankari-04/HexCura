# Build from the repo root:  docker build -f backend/Dockerfile -t carebridge-api .
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY ml ml
COPY data data
COPY scripts scripts
COPY backend backend
# Train at build time: uses UCI data if reachable, otherwise the synthetic fallback.
RUN python -m ml.train
ENV PYTHONPATH=/app:/app/backend PYTHONUNBUFFERED=1
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=10 CMD python -c "import urllib.request as u;u.urlopen('http://localhost:8000/health')"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
