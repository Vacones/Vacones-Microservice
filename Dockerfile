FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODEL_DIR=/app/modelo \
    PHOTO_DIR=/app/fotos_locales \
    TORCH_THREADS=2 \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*

COPY requirements-api.txt requirements-model.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip && \
    python -m pip install --no-cache-dir torch==2.15.0 torchvision==0.29.2 \
      --index-url https://download.pytorch.org/whl/cpu && \
    python -m pip install --no-cache-dir -r requirements-api.txt -r requirements-model.txt

COPY app/ /app/app/
COPY codigo/ /app/codigo/
COPY manifest/ /app/manifest/
RUN useradd --create-home --uid 10001 vacones
USER vacones

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
