FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt && \
    pip install --no-cache-dir paddlepaddle paddleocr || \
    echo "WARNING: PaddleOCR not installed. OCR features will be unavailable."

COPY . .

ENV PORT=10000
ENV UPLOAD_DIR=/tmp/translatepdf/uploads
ENV OUTPUT_DIR=/tmp/translatepdf/output

EXPOSE 10000

CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:10000", "--timeout", "600", "--workers", "1", "--threads", "4"]
