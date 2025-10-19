FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends     build-essential     libgl1     && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app

RUN if [ -f requirements.txt ]; then pip install --no-cache-dir -r requirements.txt;     else pip install --no-cache-dir google-cloud-storage duckdb pandas watchdog openpyxl pillow pytesseract; fi

ENV PYTHONUNBUFFERED=1
CMD ["python","-V"]
