FROM python:3.11-slim-bookworm AS backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/home/yolo/.config \
    YOLO_AUTOINSTALL=false

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --no-log-init --uid 10001 yolo

WORKDIR /app
COPY backend/requirements.txt .
RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && python -m pip install -r requirements.txt \
    && python -c "import av, cv2; av.Codec('libx264', 'w')"

COPY backend/main.py backend/video.py ./
COPY frontend/src/Manrope.ttf frontend/src/Manrope-OFL.txt ./
ADD --checksum=sha256:f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36 --chmod=644 https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n.pt ./yolov8n.pt

USER 10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

# Render chỉ chạy FastAPI. React được triển khai dưới dạng Static Site.
FROM backend AS cloud
COPY backend/cloud.py ./
ENV PORT=10000 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn cloud:app --host 0.0.0.0 --port \"$PORT\""]
