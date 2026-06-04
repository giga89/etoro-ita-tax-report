FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    poppler-utils \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
ENV PYTHONPATH=/app/src

ENTRYPOINT ["python", "-m", "etoro_tax", "--input", "/data/input", "--output", "/data/output"]
CMD ["--year", "2025"]
