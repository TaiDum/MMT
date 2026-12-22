from __future__ import annotations

import base64
from contextlib import asynccontextmanager
from io import BytesIO
from threading import Lock
from time import perf_counter
from typing import TYPE_CHECKING

import cv2
from fastapi import FastAPI, HTTPException, Response, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from PIL.Image import open as open_image
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from video import MAX_VIDEO_BYTES, render_video

if TYPE_CHECKING:
    from ultralytics import YOLO

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 16_000_000
MODEL_NAME = "yolov8n.pt"
model_lock = Lock()
video_job = Lock()


class Detection(BaseModel):
    label: str
    confidence: float
    box: tuple[float, float, float, float]


class ImageResult(BaseModel):
    detections: list[Detection]
    annotated_image: str
    inference_ms: float


@asynccontextmanager
async def lifespan(app: FastAPI):
    from ultralytics import YOLO

    app.state.model = await run_in_threadpool(YOLO, MODEL_NAME)
    yield


app = FastAPI(title="YOLO Mini Project", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok", "model": MODEL_NAME}


def detect_image(model: YOLO, contents: bytes) -> ImageResult:
    try:
        with open_image(BytesIO(contents), formats=["JPEG", "PNG", "WEBP"]) as original:
            if getattr(original, "is_animated", False):
                raise HTTPException(415, "Chỉ hỗ trợ ảnh tĩnh JPG, PNG hoặc WebP.")
            if original.width * original.height > MAX_PIXELS:
                raise HTTPException(413, "Ảnh vượt quá giới hạn 16 triệu pixel.")
            image = ImageOps.exif_transpose(original).convert("RGB")
    except Image.DecompressionBombError as error:
        raise HTTPException(413, "Ảnh vượt quá giới hạn 16 triệu pixel.") from error
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise HTTPException(415, "Không đọc được ảnh JPG, PNG hoặc WebP hợp lệ.") from error

    with model_lock:
        started = perf_counter()
        result = model.predict(image, conf=0.25, device="cpu", verbose=False)[0]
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
        detections=detections,
        annotated_image=f"data:image/jpeg;base64,{image_base64}",
        inference_ms=inference_ms,
    )


@app.post("/api/detect/image", response_model=ImageResult)
async def upload_image(file: UploadFile):
    try:
        contents = await file.read(MAX_FILE_BYTES + 1)
    finally:
        await file.close()
    if not contents:
        raise HTTPException(422, "Tệp ảnh rỗng.")
    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(413, "Tệp ảnh vượt quá giới hạn 10 MiB.")
    return await run_in_threadpool(detect_image, app.state.model, contents)


def detect_video(model: YOLO, contents: bytes) -> bytes:
    if not video_job.acquire(blocking=False):
        raise HTTPException(429, "Máy chủ đang xử lý một video khác. Hãy thử lại sau.")
    try:
        def annotate(image):
            with model_lock:
                result = model.predict(image, conf=0.25, device="cpu", verbose=False)[0]
            return result.plot()

        return render_video(contents, annotate)
    finally:
        video_job.release()


@app.post("/api/detect/video", response_class=Response, responses={200: {"content": {"video/mp4": {}}}})
async def upload_video(file: UploadFile):
    try:
        if not (file.filename or "").lower().endswith(".mp4"):
            raise HTTPException(415, "Vui lòng chọn tệp .mp4.")
        contents = await file.read(MAX_VIDEO_BYTES + 1)
    finally:
        await file.close()
    if not contents:
        raise HTTPException(422, "Tệp video rỗng.")
    if len(contents) > MAX_VIDEO_BYTES:
        raise HTTPException(413, "Video vượt quá giới hạn 25 MiB.")
    video = await run_in_threadpool(detect_video, app.state.model, contents)
    return Response(video, media_type="video/mp4", headers={"Cache-Control": "no-store"})
