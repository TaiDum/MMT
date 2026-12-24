import os
from collections.abc import Callable
from io import BytesIO

import av
import cv2
from fastapi import HTTPException
from numpy import ndarray

MAX_VIDEO_BYTES = int(os.getenv("MAX_VIDEO_MB", "25")) * 1024 * 1024
MIN_SECONDS = 5
MAX_SECONDS = 15
MAX_SOURCE_PIXELS = 1920 * 1080
MAX_SOURCE_FRAMES = 1000
OUTPUT_FPS = 10
OUTPUT_EDGE = 640
ROTATIONS = {
    90: cv2.ROTATE_90_COUNTERCLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_CLOCKWISE,
}


def read_video_duration(source, stream) -> float:
    if stream.duration is not None and stream.time_base is not None:
        return float(stream.duration * stream.time_base)
    if source.duration is not None:
        return source.duration / av.time_base
    raise HTTPException(422, "Không xác định được thời lượng video.")


def prepare_frame(frame: av.VideoFrame) -> ndarray:
    if frame.width * frame.height > MAX_SOURCE_PIXELS:
        raise HTTPException(413, "Độ phân giải video vượt giới hạn Full HD.")
    scale = min(1, OUTPUT_EDGE / max(frame.width, frame.height))
    width = max(2, int(frame.width * scale) // 2 * 2)
    height = max(2, int(frame.height * scale) // 2 * 2)
    image = frame.to_ndarray(width=width, height=height, format="bgr24")
    rotation = ROTATIONS.get(frame.rotation % 360)
    return cv2.rotate(image, rotation) if rotation is not None else image


def render_video(contents: bytes, annotate: Callable[[ndarray], ndarray]) -> bytes:
    output = BytesIO()
    try:
        with av.open(BytesIO(contents), format="mov") as source:
            if not source.streams.video or not source.metadata.get("major_brand", "").strip() or source.metadata["major_brand"].strip() == "qt":
                raise HTTPException(415, "Tệp phải là MP4 có hình ảnh.")
            stream = source.streams.video[0]
            duration = read_video_duration(source, stream)
            if not MIN_SECONDS <= duration <= MAX_SECONDS:
                raise HTTPException(422, "Video phải dài từ 5 đến 15 giây.")
            if stream.width * stream.height > MAX_SOURCE_PIXELS:
                raise HTTPException(413, "Độ phân giải video vượt giới hạn Full HD.")

            target_frames = round(duration * OUTPUT_FPS)
            start_time = None
            previous_image = None
            written = 0
            with av.open(output, mode="w", format="mp4") as destination:
                encoder = destination.add_stream("libx264", rate=OUTPUT_FPS)
                encoder.options = {"preset": "veryfast", "crf": "23"}
                encoder.pix_fmt = "yuv420p"

                def write_image(image: ndarray) -> None:
                    for packet in encoder.encode(av.VideoFrame.from_ndarray(image, format="bgr24")):
                        destination.mux(packet)

                for index, frame in enumerate(source.decode(stream), start=1):
                    if index > MAX_SOURCE_FRAMES:
                        raise HTTPException(422, "Video có quá nhiều khung hình. Hãy thử bản 30 hoặc 60 FPS.")
                    if frame.time is None:
                        raise HTTPException(415, "Video thiếu mốc thời gian khung hình.")
                    if start_time is None:
                        start_time = frame.time
                    elapsed = frame.time - start_time
                    if elapsed > MAX_SECONDS:
                        raise HTTPException(422, "Video vượt quá 15 giây.")

                    slot = min(target_frames - 1, round(elapsed * OUTPUT_FPS))
                    if slot < written:
                        continue
                    image = annotate(prepare_frame(frame))
                    if previous_image is None:
                        encoder.height, encoder.width = image.shape[:2]
                    elif image.shape != previous_image.shape:
                        raise HTTPException(415, "Không hỗ trợ video thay đổi độ phân giải giữa chừng.")
                    while written < slot and previous_image is not None:
                        write_image(previous_image)
                        written += 1
                    write_image(image)
                    written += 1
                    previous_image = image

                if previous_image is None:
                    raise HTTPException(415, "Không đọc được khung hình nào.")
                rate = float(stream.average_rate or OUTPUT_FPS)
                if elapsed + max(0.2, 1 / rate) < duration:
                    raise HTTPException(415, "Video không đầy đủ hoặc bị lỗi.")
                while written < target_frames:
                    write_image(previous_image)
                    written += 1
                for packet in encoder.encode():
                    destination.mux(packet)
    except (av.FFmpegError, EOFError) as error:
        raise HTTPException(415, "Không đọc hoặc chuyển đổi được video MP4 này.") from error
    return output.getvalue()
