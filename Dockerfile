# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    LOG_JSON=true

WORKDIR /app

# Create non-root user for container security
RUN groupadd --system appuser && useradd --system --gid appuser appuser

COPY pyproject.toml requirements.txt README.md ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY ecohome_agent ./ecohome_agent
COPY eval ./eval

RUN mkdir -p /app/data && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz')" || exit 1

CMD ["uvicorn", "ecohome_agent.server:fastapi_app", "--host", "0.0.0.0", "--port", "8080"]
