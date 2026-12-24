"""API Render, một lượt nhận diện tại một thời điểm."""

from asyncio import Lock

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse

from main import ORIGIN, app


def failure(message, code):
    headers = {"Access-Control-Allow-Origin": ORIGIN} if ORIGIN else {}
    return JSONResponse({"detail": message}, status_code=code, headers=headers)

# Cho phép phần bao multipart ngoài giới hạn 25 MiB của tệp video.
MAX_REQUEST = 26 * 1024 * 1024
processing = Lock()


@app.middleware("http")
async def limit_uploads(request: Request, call_next):
    if request.method != "POST" or not request.url.path.startswith("/api/detect/"):
        return await call_next(request)

    length = request.headers.get("content-length", "")
    if not length.isdecimal():
        return failure("Cần gửi Content-Length khi tải tệp lên.", 411)
    if int(length) > MAX_REQUEST:
        return failure("Dữ liệu gửi lên vượt quá 26 MiB.", 413)
    if processing.locked():
        return failure("Máy chủ đang xử lý tệp khác. Hãy thử lại sau.", 429)
    async with processing:
        return await call_next(request)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse(ORIGIN or "/docs")
