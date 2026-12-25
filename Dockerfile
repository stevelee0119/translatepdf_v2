FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt && \
    (pip install --no-cache-dir "paddlepaddle>=3.3.1,<4" "paddleocr[doc-parser]>=3.8.0,<4" || \
     echo "WARNING: PaddleOCR not installed. OCR features will be unavailable.")

COPY . .

# 번역 모델을 저용량 형식으로 미리 변환해 이미지에 담는다 (512MB 서버에서도 실행 가능).
RUN python -m translate.opus_model

ENV PORT=10000
ENV UPLOAD_DIR=/tmp/translatepdf/uploads
ENV OUTPUT_DIR=/tmp/translatepdf/output

EXPOSE 10000

CMD ["gunicorn", "app:app", "-c", "gunicorn.conf.py"]
