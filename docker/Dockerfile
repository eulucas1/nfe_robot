# Base image
FROM python:3.11-slim

# System deps for OCR/PDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-por \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Workdir
WORKDIR /app

# Copy deps
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir pipenv \
    && pip install --no-cache-dir -r /app/requirements.txt

# Copy project
COPY . /app

# Default env
ENV APP_ENV=dev

# Health check script
CMD ["python", "-m", "src.scripts.check_env"]
