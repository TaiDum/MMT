from __future__ import annotations

import base64
import json
import os
from collections import Counter
from contextlib import asynccontextmanager
from io import BytesIO
from threading import Lock
from time import perf_counter
from typing import TYPE_CHECKING

import cv2
from fastapi import FastAPI, Header, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, ImageOps, UnidentifiedImageError
from PIL.Image import open as open_image
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from video import MAX_VIDEO_BYTES, render_video

if TYPE_CHECKING:
    from ultralytics import YOLO

IMAGE_MB = int(os.getenv("MAX_IMAGE_MB", "10"))
MAX_FILE_BYTES = IMAGE_MB * 1024 ** 2
VIDEO_MB = MAX_VIDEO_BYTES // 1024 ** 2
DEFAULT_CONF = float(os.getenv("DEFAULT_CONFIDENCE", "0.25"))
ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").rstrip("/")
if not 0.01 <= DEFAULT_CONF <= 1 or not (1 <= IMAGE_MB <= 10 and 1 <= VIDEO_MB <= 25):
    raise ValueError("Kiểm tra DEFAULT_CONFIDENCE, MAX_IMAGE_MB và MAX_VIDEO_MB trong .env.example")
if ORIGIN and (not ORIGIN.startswith(("http://", "https://")) or "*" in ORIGIN or "/" in ORIGIN.split("://")[1]):
    raise ValueError("FRONTEND_ORIGIN cần một origin cụ thể")
MAX_PIXELS = 16_000_000
MAX_IMAGE_EDGE = 1600
MODEL_NAME = os.getenv("MODEL_NAME", "yolov8n.pt")
if MODEL_NAME not in ("yolov8n.pt", "yolov8s.pt"):
    raise ValueError("Chọn yolov8n.pt hoặc yolov8s.pt")
model_lock = Lock()
video_job = Lock()


class Detection(BaseModel):
    label: str
    confidence: float
    box: tuple[float, float, float, float]


class ImageResult(BaseModel):
    detections: list[Detection]
    count: int
    counts: dict[str, int]
    threshold: float
    annotated_image: str
    inference_ms: float


@asynccontextmanager
async def lifespan(app: FastAPI):
    from ultralytics import YOLO

    app.state.model = await run_in_threadpool(YOLO, MODEL_NAME)
    yield


app = FastAPI(title="YOLO Mini Project", lifespan=lifespan)


def configure_cors(application):
    # Chuỗi rỗng chỉ dùng khi làm thí nghiệm CORS ở máy cá nhân.
    if ORIGIN:
        application.add_middleware(
            CORSMiddleware, allow_origins=[ORIGIN], allow_methods=["GET", "POST"],
            allow_headers=["X-Confidence"], expose_headers=["X-Video-Summary", "X-Inference-Ms"],
        )


configure_cors(app)


@app.get("/api/config")
def config():
    return {"confidence": DEFAULT_CONF, "image_mb": IMAGE_MB, "video_mb": VIDEO_MB}


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok", "model": MODEL_NAME}


def detect_image(model: YOLO, contents: bytes, confidence: float) -> ImageResult:
    try:
        with open_image(BytesIO(contents), formats=["JPEG", "PNG", "WEBP"]) as original:
            # Một số JPEG điện thoại chứa ảnh phụ (MPO). Khung đầu là ảnh chính.
            if original.format == "MPO":
                original.seek(0)
            elif getattr(original, "is_animated", False):
                raise HTTPException(415, "Ảnh động không được hỗ trợ. Hãy chọn một ảnh tĩnh JPG, PNG hoặc WebP.")
            if original.width * original.height > MAX_PIXELS:
                raise HTTPException(413, "Ảnh vượt quá giới hạn 16 triệu pixel.")
            # Giảm RAM khi giải mã ảnh lớn trên máy chủ miễn phí.
            if original.format in ("JPEG", "MPO") and max(original.size) >= 2 * MAX_IMAGE_EDGE:
                original.draft("RGB", (max(1, original.width // 2), max(1, original.height // 2)))
            original.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)
            ImageOps.exif_transpose(original, in_place=True)
            image = original.convert("RGB")
    except Image.DecompressionBombError as error:
        raise HTTPException(413, "Ảnh vượt quá giới hạn 16 triệu pixel.") from error
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise HTTPException(415, "Không đọc được ảnh JPG, PNG hoặc WebP hợp lệ.") from error

    with model_lock:
        started = perf_counter()
        result = model.predict(image, conf=confidence, device="cpu", verbose=False)[0]
        inference_ms = round((perf_counter() - started) * 1000, 1)

    detections = [
        Detection(
            label=result.names[int(box.cls.item())],
            confidence=round(box.conf.item(), 4),
            box=tuple(round(value, 1) for value in box.xyxy[0].tolist()),
        )
        for box in result.boxes
    ]
    success, encoded = cv2.imencode(".jpg", result.plot(), [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not success:
        raise HTTPException(500, "Không tạo được ảnh kết quả.")
    image_base64 = base64.b64encode(encoded.tobytes()).decode("ascii")
    return ImageResult(
        detections=detections, count=len(detections), threshold=confidence,
        counts=dict(Counter(item.label for item in detections)),
        annotated_image=f"data:image/jpeg;base64,{image_base64}",
        inference_ms=inference_ms,
    )


@app.post("/api/detect/image", response_model=ImageResult)
async def upload_image(file: UploadFile, x_confidence: float = Header(DEFAULT_CONF, ge=0.01, le=1)):
    try:
        contents = await file.read(MAX_FILE_BYTES + 1)
    finally:
        await file.close()
    if not contents:
        raise HTTPException(422, "Tệp ảnh rỗng.")
    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(413, f"Tệp ảnh vượt quá giới hạn {IMAGE_MB} MiB.")
    return await run_in_threadpool(detect_image, app.state.model, contents, x_confidence)


def detect_video(model: YOLO, contents: bytes, confidence: float):
    if not video_job.acquire(blocking=False):
        raise HTTPException(429, "Máy chủ đang xử lý một video khác. Hãy thử lại sau.")
    try:
        counts = Counter()
        peaks = Counter()
        frames, seconds = 0, 0.0

        def annotate(image):
            nonlocal frames, seconds
            with model_lock:
                start = perf_counter()
                result = model.predict(image, conf=confidence, device="cpu", verbose=False)[0]
                seconds += perf_counter() - start
            by_label = Counter(result.names[int(i)] for i in result.boxes.cls.tolist())
            counts.update(by_label)
            for label, n in by_label.items():
                peaks[label] = max(peaks[label], n)
            frames += 1
            return result.plot()

        video = render_video(contents, annotate)
        summary = {"frames": frames, "counts": dict(counts), "peaks": dict(peaks),
                   "threshold": confidence, "inference_ms": round(seconds * 1000, 1)}
        return video, summary
    finally:
        video_job.release()


@app.post("/api/detect/video", response_class=Response, responses={200: {"content": {"video/mp4": {}}}})
async def upload_video(file: UploadFile, x_confidence: float = Header(DEFAULT_CONF, ge=0.01, le=1)):
    try:
        if not (file.filename or "").lower().endswith(".mp4"):
            raise HTTPException(415, "Vui lòng chọn tệp .mp4.")
        contents = await file.read(MAX_VIDEO_BYTES + 1)
    finally:
        await file.close()
    if not contents:
        raise HTTPException(422, "Tệp video rỗng.")
    if len(contents) > MAX_VIDEO_BYTES:
        raise HTTPException(413, f"Video vượt quá giới hạn {VIDEO_MB} MiB.")
    video, summary = await run_in_threadpool(detect_video, app.state.model, contents, x_confidence)
    return Response(video, media_type="video/mp4", headers={
        "Cache-Control": "no-store",
        "X-Video-Summary": json.dumps(summary, separators=(",", ":")),
        "X-Inference-Ms": str(summary["inference_ms"]),
    })
