"""Một tiến trình phục vụ cả React và API khi triển khai trên Render."""

from asyncio import Lock

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from main import app

# Cho phép phần bao multipart ngoài giới hạn 25 MiB của tệp video.
MAX_REQUEST = 26 * 1024 * 1024
processing = Lock()


@app.middleware("http")
async def limit_uploads(request: Request, call_next):
    if request.method != "POST" or not request.url.path.startswith("/api/detect/"):
        return await call_next(request)

    length = request.headers.get("content-length", "")
    if not length.isdecimal():
        return JSONResponse({"detail": "Cần gửi Content-Length khi tải tệp lên."}, status_code=411)
    if int(length) > MAX_REQUEST:
        return JSONResponse({"detail": "Dữ liệu gửi lên vượt quá 26 MiB."}, status_code=413)
    if processing.locked():
        return JSONResponse({"detail": "Máy chủ đang xử lý tệp khác. Hãy thử lại sau."}, status_code=429)
    async with processing:
        return await call_next(request)


# Đặt cuối để các đường dẫn /api/ đã khai báo trong main được xét trước.
app.mount("/", StaticFiles(directory="static", html=True), name="frontend")
