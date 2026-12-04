# Unified Application Container for REVA Smart Campus Platform (PACD-RAG)
# Python 3.12 Slim (replaces EOL 3.10-slim; single Uvicorn listener on 8002)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH="/app/student_success_platform/src:/app" \
    PORT=8002

WORKDIR /app

# Minimal OS dependencies (no Node.js runtime needed — native Python smtplib used)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

COPY . .

EXPOSE 8002

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8002/api/health || exit 1

CMD ["python", "app.py"]
