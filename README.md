# YOLO Lab · Phát hiện đối tượng từ máy cá nhân đến cloud

**Mạng máy tính · Nguyễn Đức Tài · MSSV 20233628**

Ứng dụng nhận ảnh hoặc MP4 ngắn, chạy YOLOv8 Nano đã huấn luyện sẵn trên CPU và trả kết quả có khung, nhãn và điểm tin cậy. Người dùng có thể điều chỉnh ngưỡng phát hiện trước khi gửi. Không cần tài khoản, cơ sở dữ liệu hay GPU.

**[Mở ứng dụng](https://mmt-yolo-web-taidum.onrender.com/)** · [Health check](https://mmt-yolo-lab.onrender.com/health) · [OpenAPI](https://mmt-yolo-lab.onrender.com/docs)

[15 câu hỏi mạng](NETWORK.md) · [Gói tin Wireshark](network/README.md) · [Kiến trúc và phép đo](docs/network-analysis.md) · [Triển khai và khôi phục](docs/deploy.md) · [Kịch bản 10 phút](docs/demo.md) · [Tự đánh giá](docs/tu-danh-gia.md)

## Thử nhanh

1. Mở trang và đợi [API](https://mmt-yolo-lab.onrender.com/health) trả `status: ok`. Render Free có thể cần khởi động lại sau thời gian nghỉ.
2. Chọn **Chọn ảnh** để mở tệp trên máy, giữ ngưỡng 25%, bấm **Nhận diện**. Đọc nhãn tiếng Việt, điểm tin cậy và khung. Tăng lên 50% rồi gửi lại để so sánh.
3. Chọn **Video MP4 → Chọn video → Nhận diện**. Khi xử lý xong, phát hoặc tải video, xem tổng lượt theo lớp và số lượng lớn nhất trong một khung.
4. Chỉ gửi dữ liệu được phép chia sẻ. Có thể tải [ảnh kiểm thử](frontend/public/bus.jpg) và [clip kiểm thử 6 giây](frontend/public/bus-demo.mp4) trong kho về máy rồi chọn tệp bằng giao diện. Ảnh gốc là [ảnh xe buýt của Ultralytics](https://ultralytics.com/images/bus.jpg).

| Ảnh và thống kê trên Render | Video và bảng đếm trên Render |
|---|---|
| [![Kết quả ảnh](docs/anh-render.jpg)](docs/anh-render.jpg) | [![Kết quả video](docs/video-render.jpg)](docs/video-render.jpg) |

Mô hình có thể nhận sai. Ở một lần thử trên Render, khung `stop sign` có độ tin cậy 25,51%, chỉ cao hơn ngưỡng 25% một chút. Ở [lần kiểm tra ngưỡng 50% tại máy](docs/anh-50.jpg), ảnh mẫu còn 3 người và 1 xe buýt. Cùng một người xuất hiện qua 10 khung có thể được tính 10 lượt. Ứng dụng không gán ID để theo dõi cá thể.

## Kiến trúc

```mermaid
flowchart TB
  B["Trình duyệt · React"]
  subgraph local["Docker Compose · mạng bridge mmt_default"]
    N["Frontend · Nginx"]
    A["Backend · FastAPI"]
    Y["YOLOv8n CPU"]
    N -->|"HTTP TCP 8000 · backend:8000"| A
    A -->|"Gọi Python nội bộ · không có cổng"| Y
  end
  B -->|"HTTP TCP 8080 · Lima và DNAT tới 8080"| N
  subgraph render["Render"]
    S["Static Site · HTML, CSS, JS"]
    P["Điểm tiếp nhận HTTPS của API"]
    R["Web Service Docker · FastAPI"]
    M["YOLOv8n CPU"]
    P -->|"HTTP TCP PORT · mặc định 10000"| R
    R -->|"Gọi Python nội bộ · không có cổng"| M
  end
  G["GitHub · TaiDum/MMT · main"]
  B -->|"HTTPS TCP 443 · tải React và mẫu"| S
  B -->|"HTTPS TCP 443 · OPTIONS, POST, GET"| P
  G -->|"Đồng bộ mã qua HTTPS TCP 443"| S
  G -->|"Đồng bộ mã qua HTTPS TCP 443"| R
```

Mũi tên từ GitHub thể hiện luồng mã khi triển khai. Static Site phục vụ ứng dụng cho trình duyệt. **Trình duyệt** gửi tệp thẳng đến miền API. Phản hồi đi ngược về client qua chính kết nối của yêu cầu. [Sơ đồ và từng chặng](docs/network-analysis.md).

## Chạy bằng Docker Compose

Cần Docker Engine và Compose v2 trên Linux, Docker Desktop hoặc Docker chạy qua máy ảo Linux. Mở terminal tại thư mục chứa README. Lần build đầu cần Internet để tải image, thư viện CPU và trọng số.

```sh
docker compose up --build
```

Đợi backend và frontend báo healthy. Mở [http://127.0.0.1:8080](http://127.0.0.1:8080). Để chạy nền, dùng `docker compose up --build -d --wait`. Chỉ cổng 8080 trên loopback được công bố. Không cần cài Python hoặc Node ở máy host.

| Việc cần làm | Lệnh |
|---|---|
| Chỉ build | `docker compose build` |
| Xem trạng thái | `docker compose ps` |
| Kiểm tra API | `curl -i http://127.0.0.1:8080/health` |
| Đọc log | `docker compose logs -f --tail 50` |
| Dừng, giữ container | `docker compose stop` |
| Chạy lại | `docker compose start` |
| Dọn container và mạng của dự án | `docker compose down --remove-orphans` |

Tùy chọn sao chép `.env.example` thành `.env` để thay đổi cấu hình trước khi chạy lại Compose. Dữ liệu kết quả được trả trong phản hồi, không cần volume lưu tệp. Trên Mac đã thiết lập Lima riêng cho dự án, có thể chạy `sh scripts/demo.sh up`, `sh scripts/demo.sh network` và `sh scripts/demo.sh logs`. Dùng `sh scripts/demo.sh rebuild` khi sửa mã. `sh scripts/demo.sh down` dừng cả máy ảo riêng.

## Chạy trực tiếp khi phát triển

Dùng Python 3.11 và Node.js 22.12 trở lên thuộc nhánh 22. Các lệnh bên dưới dành cho Linux, WSL2 hoặc macOS. Mở hai terminal tại thư mục dự án. Không chạy một backend khác cùng cổng 8000.

**Terminal 1 · FastAPI**

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements-test.txt
mkdir -p .runtime
cd .runtime
export YOLO_CONFIG_DIR="$PWD/config" YOLO_AUTOINSTALL=false
export FRONTEND_ORIGIN=http://localhost:5173
python -m uvicorn main:app --app-dir ../backend --host 127.0.0.1 --port 8000
```

Lần đầu Ultralytics tải `yolov8n.pt` vào thư mục làm việc. Chờ thông báo khởi động xong. Kiểm tra [health](http://127.0.0.1:8000/health) và [OpenAPI của backend](http://127.0.0.1:8000/docs).

**Terminal 2 · React và Vite**

```sh
cd frontend
npm ci
VITE_API_URL=http://localhost:8000 npm run dev -- --host localhost --port 5173
```

Mở [http://localhost:5173](http://localhost:5173) để thử hai origin. Nếu bỏ `VITE_API_URL`, Vite chuyển tiếp `/api/` và `/health` đến FastAPI trên máy. Vite chỉ đọc biến công khai lúc chạy hoặc build. Biến trong `.env` ở thư mục gốc được Compose đọc, còn lệnh Python trực tiếp dùng biến được export.

## Kiểm thử

Từ thư mục gốc, kích hoạt môi trường Python như trên rồi chạy các lệnh dưới đây.

```sh
. .venv/bin/activate
python -m pytest -q
```

11 bài kiểm thử với mô hình thật bao gồm health check, OpenAPI, JPEG thông thường, JPEG có ảnh phụ và hướng xoay EXIF, PNG và WebP động, tệp rỗng, giả JPG, tệp quá lớn, ngưỡng sai, CORS và MP4. [Kết quả Linux](docs/measurements/pytest.txt). Để kiểm tra cả HTTP qua Nginx với Docker đang chạy, dùng `python3 scripts/check_demo.py` hoặc thêm `--decode` khi đã cài Pillow và PyAV.

## Giao diện API

| Phương thức và đường dẫn | Dữ liệu | Kết quả thành công |
|---|---|---|
| `GET /health` | Không cần tệp | JSON trạng thái và mô hình. `/api/health` là đường dẫn tương thích. |
| `GET /api/config` | Không cần tệp | Ngưỡng mặc định và giới hạn dung lượng. |
| `POST /api/detect/image` | Trường `file` trong `multipart/form-data` | JSON chứa `count`, `counts`, `detections`, `labels_vi`, `threshold`, `inference_ms` và JPEG Base64 `annotated_image`. Mỗi phần tử gồm `label` (tên COCO), `label_vi`, `confidence` và `box` theo pixel x1, y1, x2, y2. |
| `POST /api/detect/video` | MP4 trong trường `file` | Thân `video/mp4`. Header `X-Video-Summary` chứa JSON gồm frames, counts, peaks, labels_vi, threshold, inference_ms. Header `X-Inference-Ms` ghi tổng thời gian dự đoán. |
| `GET /docs` | Mở trực tiếp tại miền API | Swagger UI, thử endpoint. |

Hai POST nhận header tùy chọn `X-Confidence` từ 0,01 đến 1, mặc định 0,25. Dùng dấu chấm khi gửi số trong HTTP.

YOLO vẫn dùng các lớp COCO gốc làm khóa trong API. Ứng dụng dùng bảng tên tiếng Việt cho thống kê và Pillow với font Manrope để vẽ nhãn có dấu lên ảnh hoặc video. Trước khi gửi tệp, giao diện kiểm tra `/health` để chờ dịch vụ sẵn sàng khi Render Free khởi động lại.

```sh
BASE=http://127.0.0.1:8080
curl -fsS -H 'X-Confidence: 0.50' -F 'file=@frontend/public/bus.jpg' "$BASE/api/detect/image" -o result.json
curl -fsS -D - -F 'file=@frontend/public/bus-demo.mp4' "$BASE/api/detect/video" -o yolo-ket-qua.mp4
```

## Giới hạn và triển khai

- Ảnh tĩnh JPG/JPEG, PNG, WebP đến 10 MiB và 16 triệu pixel. Với JPEG có ảnh phụ (MPO), ứng dụng đọc ảnh chính và áp dụng hướng xoay EXIF. Ảnh lớn được thu nhỏ theo tỷ lệ để cạnh dài tối đa 1 600 pixel, giúp giảm bộ nhớ trên Render Free. Tọa độ khung được tính trên ảnh kết quả. PNG và WebP động trả lỗi 415.
- MP4 dài 5–15 giây, tối đa 25 MiB, 2 073 600 pixel mỗi khung và 1 000 khung nguồn. Kết quả H.264, 10 khung/giây, cạnh dài tối đa 640 pixel, không âm thanh.
- Upload không có Content-Length trên cloud có thể nhận 411. Các lỗi thường gặp gồm 413 vượt dung lượng hoặc độ phân giải, 415 sai định dạng, 422 tệp rỗng, thời lượng hoặc tham số sai, 429 đang bận. Hãy đọc `detail` và thử lại khi hết bận.
- [Blueprint](render.yaml) cấu hình Web Service Docker Free và Static Site, tự triển khai từ `main`. Không cần secret cho mô hình. Xem [biến môi trường, hạn mức, triển khai và quay lại bản cũ](docs/deploy.md).
- Render Free có giới hạn CPU và bộ nhớ. Mỗi tiến trình cloud chỉ nhận một lượt nhận diện đồng thời. Khởi động trước khi demo vài phút. Trong [lần đo trên trình duyệt](docs/measurements/render-log.txt), clip 6 giây mất tổng 52,9 giây. Số liệu phụ thuộc tải máy. Nếu gặp timeout, thử clip ngắn hoặc giảm độ phân giải.
- Hướng cải tiến là đo lại khi giảm tần suất dự đoán từ 10 xuống 5 khung/giây và so sánh số lượt bỏ sót đối tượng chuyển động nhanh. Cần đánh giá trên nhiều ảnh thay vì suy luận độ chính xác từ một ảnh mẫu.

## Công cụ AI và phạm vi thực hiện

Dự án sử dụng OpenAI Codex để hỗ trợ xây dựng và chỉnh sửa code, chạy kiểm thử, cấu hình Docker và Render, thu thập số liệu và soạn tài liệu. YOLOv8n dùng trọng số có sẵn. Các tệp bắt gói được thu từ lưu lượng kiểm thử của dự án. Trong buổi bảo vệ, người trình bày cần giải thích được mã, số liệu và giới hạn của từng phép đo.
