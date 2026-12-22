# YOLO Lab · Dữ liệu đi qua mạng như thế nào?

**Kết quả ngày 22/12/2026.** Cả ba cấu hình chạy thử trên cùng một máy Mac. Ảnh mẫu có 1 xe buýt và 4 người theo kết quả YOLO. Clip mẫu dài 6 giây trả về 60 khung hình H.264, 480 × 640, không âm thanh. Các số đo bên dưới chỉ phản ánh lần thử này trên máy cá nhân.

## 1. Từ trình duyệt tới YOLO

| Cấu hình | Đường đi của yêu cầu |
|---|---|
| Phát triển | Trình duyệt → Vite ở `127.0.0.1:5173` → FastAPI ở `127.0.0.1:8000` → YOLO |
| Docker Compose | Trình duyệt → `127.0.0.1:8080` → Lima và Docker → Nginx ở `frontend:8080` → FastAPI ở `backend:8000` → YOLO |
| Thử cấu hình Render trên Mac | Trình duyệt → `127.0.0.1:10000` → một container chạy FastAPI, phục vụ cả tệp React và API |

Khi mở trang, trình duyệt tải HTML, CSS và JavaScript bằng `GET`. Nút **Thử ảnh mẫu** tải `/bus.jpg`. Nút **Nhận diện** mới gửi tệp bằng `POST /api/detect/image`. React tạo `FormData` với trường `file`. Trình duyệt tự thêm dấu phân cách giữa các phần của `multipart/form-data`.

FastAPI kiểm tra tệp, giải mã và gọi YOLO trong cùng tiến trình. Ảnh trả về dưới dạng JSON gồm nhãn, độ tin cậy, tọa độ, thời gian dự đoán và JPEG mã hóa Base64. Với `POST /api/detect/video`, máy chủ vẽ khung lên video rồi trả dữ liệu nhị phân `video/mp4`. Trình duyệt phát bản đã tải về qua một URL `blob:`.

## 2. Chứng minh có hai kết nối trong Docker

Khi chạy `sh scripts/demo.sh network`, máy thử chỉ công bố cổng `8080` qua địa chỉ loopback. `8000/tcp` trong kết quả `compose ps` là cổng nội bộ. Trong container frontend, DNS của Docker ở `127.0.0.11` phân giải `backend` thành `172.18.0.2`. Frontend có địa chỉ `172.18.0.3`. Các IP có thể đổi khi tạo lại mạng, nên Nginx dùng tên dịch vụ.

[Log rút gọn của lần thử trên trình duyệt](measurements/browser.log) cho thấy:

```text
Nginx    172.18.0.1        "POST /api/detect/video HTTP/1.1" 200 755728
FastAPI  172.18.0.3:36830  "POST /api/detect/video HTTP/1.0" 200 OK
```

Nginx nhận yêu cầu thứ nhất rồi mở kết nối TCP riêng đến FastAPI. Do đó FastAPI thấy địa chỉ của Nginx. Log cũng cho thấy hai chặng có thể dùng phiên bản HTTP khác nhau. Trình duyệt chỉ gọi một origin duy nhất nên không cần cho phép truy cập chéo origin qua CORS. Nhập `127.0.0.1` trực tiếp không cần phân giải tên miền công cộng.

## 3. Kích thước và thời gian đo bằng curl

| Lần thử | Dữ liệu | HTTP | Gửi (byte) | Nhận (byte) | Tổng (giây) |
|---|---|---:|---:|---:|---:|
| [Vite](measurements/vite.json) | Ảnh | 200 | 137 616 | 311 876 | 0,368 |
| Vite | Video | 200 | 761 863 | 768 017 | 2,651 |
| [Compose](measurements/compose.json) | Ảnh | 200 | 137 616 | 311 876 | 0,205 |
| Compose | Video | 200 | 761 863 | 755 728 | 6,856 |
| [Một container trên Mac](measurements/cloud-local.json) | Ảnh | 200 | 137 616 | 311 876 | 0,295 |
| Một container trên Mac | Video | 200 | 761 863 | 755 728 | 7,061 |

- Ảnh gốc có 137 419 byte. Phần thân gửi lên lớn hơn 197 byte do các trường và dấu phân cách của multipart. Hai cột kích thước đo phần thân HTTP, chưa tính header HTTP hay chi phí TCP/IP.
- Ở lần đo Compose, YOLO dự đoán ảnh trong 167,6 ms. Tổng thời gian khoảng 204,8 ms. Khoảng 37,2 ms còn lại bao gồm truyền dữ liệu, giải mã, vẽ khung, mã hóa và các bước khác.
- Máy ảo Lima có 2 CPU ảo và 2,5 GiB RAM. Bản một container được thử với giới hạn 1 CPU và 512 MiB. Mỗi số là một quan sát. Khác biệt CPU, bộ nhớ, trạng thái khởi động mô hình và tải máy đều có thể ảnh hưởng. Muốn so sánh hiệu năng, cần làm nóng mô hình, lặp nhiều lần và so sánh trung vị.

## 4. Cách trình bày khi bảo vệ

1. Chạy `sh scripts/demo.sh up` rồi `sh scripts/demo.sh network`. Chỉ ra cổng trình duyệt dùng và địa chỉ của backend.
2. Mở DevTools → **Network**, bấm **Thử ảnh mẫu** rồi **Nhận diện**. Phân biệt `GET` lấy ảnh mẫu và `POST` gửi ảnh lên. Xem mục **Headers**, **Payload**, **Response** và **Timing**.
3. Chạy video mẫu. Đối chiếu kiểu phản hồi `video/mp4` với JSON của ảnh. Chạy `sh scripts/demo.sh logs` để tìm hai dòng `POST` ở hai container.
4. Chạy `python3 scripts/check_demo.py` để lặp lại. Gửi nhầm định dạng trả `415`. Tệp MP4 rỗng trả `422`. Bản một container đã nhận clip 5 và 15 giây, từ chối clip 4 và 16 giây. Khi video đang xử lý, một yêu cầu nhận diện khác trả `429` trong khi `/api/health` vẫn trả `200`.

## 5. Khi truy cập qua Internet

Với địa chỉ tên miền công khai, trình duyệt cần phân giải DNS và thiết lập kết nối HTTPS. [Render kết thúc TLS ở lớp tiếp nhận](https://render.com/docs/web-services) rồi chuyển yêu cầu đến cổng của ứng dụng. Trình duyệt vẫn gọi đường dẫn tương đối `/api/…`. Khi có URL thực, dùng `dig` và `curl` theo [hướng dẫn triển khai](deploy.md) để ghi số liệu Internet riêng.
