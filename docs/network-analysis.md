# YOLO Lab · Dữ liệu đi qua mạng như thế nào?

**Kết quả ngày 22/12/2026.** Ba cấu hình đầu chạy trên Mac. Cấu hình thứ tư chạy trên Render Free, được truy cập từ cùng máy Mac qua Internet. Cả bốn cấu hình nhận diện 1 xe buýt và 4 người trong ảnh mẫu. Render còn dự đoán thêm một biển STOP với độ tin cậy thấp. Clip mẫu dài 6 giây trả về 60 khung hình H.264, 480 × 640, không âm thanh. Các số đo phản ánh từng lần thử và có thể thay đổi.

## 1. Từ trình duyệt tới YOLO

| Cấu hình | Đường đi của yêu cầu |
|---|---|
| Phát triển | Trình duyệt → Vite ở `127.0.0.1:5173` → FastAPI ở `127.0.0.1:8000` → YOLO |
| Docker Compose | Trình duyệt → `127.0.0.1:8080` → Lima và Docker → Nginx ở `frontend:8080` → FastAPI ở `backend:8000` → YOLO |
| Thử cấu hình Render trên Mac | Trình duyệt → `127.0.0.1:10000` → một container chạy FastAPI, phục vụ cả tệp React và API |
| [Render Free](https://mmt-yolo-lab.onrender.com/) | Sau khi tra DNS, trình duyệt → HTTPS tới `mmt-yolo-lab.onrender.com` → dịch vụ Docker của Render → FastAPI → YOLO |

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
| [Render Free](measurements/render.json) | Ảnh | 200 | 137 616 | 314 128 | 2,465 |
| Render Free | Video | 200 | 761 863 | 773 645 | 60,360 |

- Ảnh gốc có 137 419 byte. Phần thân gửi lên lớn hơn 197 byte do các trường và dấu phân cách của multipart. Hai cột kích thước đo phần thân HTTP, chưa tính header HTTP hay chi phí TCP/IP.
- Ở lần đo Compose, YOLO dự đoán ảnh trong 167,6 ms. Tổng thời gian khoảng 204,8 ms. Khoảng 37,2 ms còn lại bao gồm truyền dữ liệu, giải mã, vẽ khung, mã hóa và các bước khác.
- Máy ảo Lima có 2 CPU ảo và 2,5 GiB RAM. Bản một container được thử với giới hạn 1 CPU và 512 MiB. Mỗi số là một quan sát. Khác biệt CPU, bộ nhớ, trạng thái khởi động mô hình và tải máy đều có thể ảnh hưởng. Muốn so sánh hiệu năng, cần làm nóng mô hình, lặp nhiều lần và so sánh trung vị.

## 4. Cách trình bày khi bảo vệ

1. Chạy `sh scripts/demo.sh up` rồi `sh scripts/demo.sh network`. Chỉ ra cổng trình duyệt dùng và địa chỉ của backend.
2. Mở DevTools → **Network**, bấm **Thử ảnh mẫu** rồi **Nhận diện**. Phân biệt `GET` lấy ảnh mẫu và `POST` gửi ảnh lên. Xem mục **Headers**, **Payload**, **Response** và **Timing**.
3. Chạy video mẫu. Đối chiếu kiểu phản hồi `video/mp4` với JSON của ảnh. Chạy `sh scripts/demo.sh logs` để tìm hai dòng `POST` ở hai container.
4. Chạy `python3 scripts/check_demo.py` để lặp lại. Gửi nhầm định dạng trả `415`. Tệp MP4 rỗng trả `422`. Bản một container đã nhận clip 5 và 15 giây, từ chối clip 4 và 16 giây. Khi video đang xử lý, một yêu cầu nhận diện khác trả `429` trong khi `/api/health` vẫn trả `200`.

## 5. Khi truy cập qua Internet

Với địa chỉ tên miền công khai, trình duyệt cần phân giải DNS và thiết lập kết nối HTTPS. [Render kết thúc TLS ở lớp tiếp nhận](https://render.com/docs/web-services) rồi chuyển yêu cầu đến cổng của ứng dụng. Trình duyệt vẫn gọi đường dẫn tương đối `/api/…`.

### Kết quả đo trên dịch vụ công khai

Tệp [render.json](measurements/render.json) lưu số liệu ở thời điểm `2026-12-22T16:01:54+00:00`. Tên miền trỏ tới hai địa chỉ IPv4 qua chuỗi bản ghi CNAME ở lần tra cứu này. Địa chỉ có thể thay đổi và không xác định trực tiếp IP của container.

Một lần gọi [GET /api/health](https://mmt-yolo-lab.onrender.com/api/health) dùng HTTP/2 và nhận mã 200. Các mốc sau là thời gian cộng dồn tính từ lúc curl bắt đầu yêu cầu.

| Mốc | Mili giây |
|---|---:|
| Phân giải DNS xong | 23,7 |
| Kết nối TCP xong | 58,5 |
| Bắt tay TLS xong | 103,9 |
| Nhận byte phản hồi đầu tiên | 757,0 |
| Đọc xong phản hồi | 757,2 |

Với ảnh, thời gian dự đoán do API báo là 1399,4 ms, trong khi thời gian yêu cầu trọn vẹn là 2464,5 ms. Với video, curl nhận byte đầu tiên sau 59,821 giây và tải xong sau 60,360 giây. Máy chủ hoàn thành bước tạo video trước khi gửi phản hồi. Khoảng chờ trước byte đầu tiên vì vậy tính cả thời gian xử lý trên máy chủ.

Có thể lặp lại bằng `python3 scripts/check_demo.py https://mmt-yolo-lab.onrender.com` hoặc làm theo [hướng dẫn đo kết nối](deploy.md).

Trong lần kiểm tra lại ảnh, nhãn `stop sign` đạt 25,51%, chỉ cao hơn ngưỡng 25% một chút. Khung nằm sát mép trái. Đây là dự đoán của mô hình, cần xem lại bằng mắt trước khi coi là biển báo thật. Điểm số gần ngưỡng khiến kết quả đếm dễ thay đổi giữa các môi trường chạy.

Khi thử ở giới hạn 15 giây bằng các khung hình lặp từ clip mẫu, máy chủ trả HTTP 200 sau 143,1 giây. Tệp H.264 có dung lượng 2 085 760 byte và giải mã đủ 150 khung hình. Nếu thời gian trình bày ngắn, có thể chạy video trước và giải thích luồng mạng trong lúc chờ.
