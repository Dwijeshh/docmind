FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-eng && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY docmind ./docmind
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir '.[ml]'

RUN useradd --create-home docmind && \
    mkdir -p /data/uploads /home/docmind/.cache && \
    chown -R docmind:docmind /data /home/docmind/.cache
USER docmind

CMD ["uvicorn", "docmind.api:app", "--host", "0.0.0.0", "--port", "8000"]
