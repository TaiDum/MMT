# YOLO Lab — Mini project Mạng máy tính

YOLOv8 Nano phát hiện đối tượng trong ảnh hoặc video MP4 dài 5–15 giây. React gửi tệp đến FastAPI, mô hình chạy bằng CPU và trả kết quả có khung nhận diện.

## Thử trực tuyến

[Mở YOLO Lab trên Render](https://mmt-yolo-lab.onrender.com/) · [Kiểm tra API](https://mmt-yolo-lab.onrender.com/api/health)

Chọn **Thử ảnh mẫu → Nhận diện** để xem khung và nhãn trên ảnh xe buýt. Để thử video, chọn **Video MP4 → Thử video mẫu → Nhận diện** rồi bấm phát ở khung kết quả. Khi thử qua Internet, clip mẫu dài 6 giây mất khoảng 60,4 giây để gửi, xử lý và tải kết quả về. Clip thử 15 giây mất khoảng 143 giây. Thời gian thực tế có thể thay đổi.

Dịch vụ công khai dùng gói Free và có thể mất một lúc để khởi động lại sau thời gian không hoạt động. Chỉ gửi ảnh hoặc clip được phép chia sẻ. Nếu muốn dùng tệp riêng tư, hãy chạy trên máy cá nhân.

## Chạy nhanh từ VS Code trên Mac đã cấu hình

Mở đúng thư mục `Documents/MMT`. Chọn **Terminal → New Terminal** rồi chạy:

```sh
sh scripts/demo.sh up
```

Mở <http://127.0.0.1:8080>. Chọn **Thử ảnh mẫu → Nhận diện**, sau đó **Video MP4 → Thử video mẫu → Nhận diện**. Clip mẫu dài 6 giây. Bấm phát khung **Kết quả YOLO** để xem video đã xử lý.

| Lệnh | Tác dụng |
|---|---|
| `sh scripts/demo.sh ps` | Xem trạng thái hai container |
| `sh scripts/demo.sh network` | Kiểm tra DNS và gọi API từ bên trong frontend |
| `sh scripts/demo.sh logs` | Xem yêu cầu đi qua Nginx và FastAPI |
| `sh scripts/demo.sh rebuild` | Build lại sau khi sửa mã |
| `sh scripts/demo.sh down` | Dừng hai container và máy ảo Lima riêng của dự án |
| `python3 scripts/check_demo.py` | Thử trang web, API, hai mẫu và ba trường hợp tệp lỗi bằng curl |
| `python3 scripts/check_demo.py --decode` | Kiểm tra thêm JPEG và giải mã cả 60 khung hình, cần môi trường Python có Pillow và PyAV |

Trên Mac đã cấu hình, lệnh trên dùng máy ảo Lima `mmt` thông qua hai liên kết trong `.runtime`. Máy ảo và liên kết chỉ tồn tại trên máy này. Khi sao chép mã sang máy khác, dùng Docker Compose theo phần dưới.

Để chuẩn bị bảo vệ, xem [phân tích đường đi của dữ liệu và số đo](docs/network-analysis.md). Để chạy bản một container, xem [hướng dẫn Render](docs/deploy.md).

## Chạy bằng Docker Compose

Cài và mở [Docker Desktop](https://www.docker.com/products/docker-desktop/) hoặc dùng Docker Engine với Compose v2. Trong terminal của VS Code, chạy từ thư mục `MMT`:

```sh
docker compose up --build -d --wait
docker compose ps
```

Lần build đầu cần Internet để tải các image nền, thư viện và trọng số YOLO. Khi backend báo `healthy`, mở <http://127.0.0.1:8080> và thử lần lượt ảnh và video mẫu. Cổng này khác `5173` của Vite nên hai bản có thể chạy song song.

```sh
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS -F 'file=@frontend/public/bus.jpg' http://127.0.0.1:8080/api/detect/image -o result.json
curl -fsS -F 'file=@frontend/public/bus-demo.mp4' http://127.0.0.1:8080/api/detect/video -o yolo-ket-qua.mp4
```

Dùng `docker compose logs -f` để xem log và `docker compose down` để dừng. Khi sửa mã, chạy lại `docker compose up --build -d` để cập nhật container. Muốn thấy thay đổi giao diện ngay khi lưu file, dùng cách chạy Vite ở mục tiếp theo.

**Luồng mạng trong Docker:** Trình duyệt kết nối tới `127.0.0.1:8080` trên Mac, rồi Docker chuyển tiếp đến Nginx trong container `frontend`. Nginx phục vụ giao diện React và chuyển các đường dẫn `/api/` tới `backend:8000`. Tên `backend` được phân giải bởi DNS nội bộ trên mạng Compose; cổng `8000` không mở ra máy host. Trình duyệt dùng một origin cho cả giao diện và API nên không cần cấu hình CORS.

## Chạy trên máy cá nhân

Cần Python 3.11 và Node.js 22 (từ 22.12). Mở hai cửa sổ terminal, cả hai bắt đầu ở thư mục chứa README này.

**Terminal 1 — FastAPI**

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
mkdir -p .runtime
cd .runtime
YOLO_CONFIG_DIR="$PWD/config" YOLO_AUTOINSTALL=false python -m uvicorn main:app --app-dir ../backend --host 127.0.0.1 --port 8000
```

Lần đầu chạy cần mạng để tải `yolov8n.pt` vào `.runtime`. Chờ tới khi backend báo `Application startup complete`.

**Terminal 2 — React/Vite**

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Mở <http://127.0.0.1:5173>, chọn **Thử ảnh mẫu**, rồi bấm **Nhận diện**. Ảnh mẫu lấy từ [Ultralytics](https://ultralytics.com/images/bus.jpg). Có thể thay bằng ảnh tĩnh JPG, PNG hoặc WebP, tối đa 10 MiB và 16 triệu pixel.

### Nhận diện video

1. Chọn **Video MP4**, rồi chọn tệp từ máy hoặc bấm **Thử video mẫu**. Clip mẫu dài 6 giây, được tạo từ ảnh xe buýt bằng hiệu ứng zoom.
2. Bấm **Nhận diện**. Chờ YOLO xử lý; thời gian chờ phụ thuộc cấu hình máy.
3. Phát video kết quả ngay trên trang hoặc bấm **Tải MP4 kết quả**.

Bản demo nhận video MP4 từ 5 đến 15 giây, tối đa 25 MiB và 2.073.600 pixel mỗi khung hình. Kết quả là MP4 H.264 không có âm thanh, 10 khung hình/giây và cạnh dài tối đa 640 pixel để giảm thời gian xử lý bằng CPU. YOLO nhận diện đối tượng theo từng khung hình; bản này không gán ID để theo dõi cùng một đối tượng qua nhiều khung hình.

## Quan sát luồng mạng

1. Mở DevTools → **Network**, rồi chạy nhận diện ảnh mẫu.
2. Chọn `POST /api/detect/image`. Trong **Headers** và **Payload**, tìm mã trạng thái và tệp `file` được gửi bằng `multipart/form-data`.
3. Trong **Response**, xem `detections` (nhãn, điểm tin cậy và tọa độ `[x1, y1, x2, y2]`), `annotated_image` (ảnh Base64) và `inference_ms`.
4. Khi chạy ngoài Docker, trình duyệt gửi yêu cầu tới Vite ở cổng `5173`. Vite chuyển tiếp `/api` vào FastAPI ở cổng `8000`, nên trình duyệt chỉ thấy một origin. FastAPI gọi YOLO trong cùng tiến trình, không gửi ảnh tới một API AI từ xa. Vì đây là demo local, HTTP đi qua loopback, không qua Internet hay HTTPS.

`inference_ms` đo thời gian thực hiện lệnh dự đoán, còn thời gian phía trình duyệt tính từ lúc gửi yêu cầu đến khi đọc xong JSON. Phần chênh lệch không phải toàn bộ là độ trễ mạng: nó còn gồm thời gian chờ, giải mã ảnh, vẽ và mã hóa kết quả, v.v.

Với video, xem `POST /api/detect/video`: trình duyệt gửi MP4 bằng `multipart/form-data`, nhưng phản hồi thành công là dữ liệu nhị phân `video/mp4` thay vì JSON. Thời gian trên giao diện tính cả gửi file, xử lý trên máy chủ và tải video kết quả. Đây là xử lý sau khi tải lên, không phải phát trực tiếp trong lúc YOLO đang chạy.

Kiểm tra backend không cần frontend (từ thư mục gốc):

```sh
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -F 'file=@frontend/public/bus.jpg' http://127.0.0.1:8000/api/detect/image -o result.json
curl -fsS -F 'file=@frontend/public/bus-demo.mp4' http://127.0.0.1:8000/api/detect/video -o yolo-ket-qua.mp4
```
