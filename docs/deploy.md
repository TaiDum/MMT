# Triển khai miễn phí và khôi phục

[React](https://mmt-yolo-web-taidum.onrender.com/) · [FastAPI](https://mmt-yolo-lab.onrender.com/docs) · [Health](https://mmt-yolo-lab.onrender.com/health) · [Cấu hình Blueprint](../render.yaml)

## Hai dịch vụ từ cùng kho

Bản triển khai trên Render sử dụng duy nhất một Web Service **Free** và một Static Site miễn phí. Hai dịch vụ lấy mã từ nhánh `main` của kho GitHub riêng tư. Truy cập website không cần quyền đọc repo. Để xem bài nộp, giảng viên cần có quyền đọc repo.

| Mục | API | Giao diện |
|---|---|---|
| Tên | `mmt-yolo-lab` | `mmt-yolo-web-taidum` |
| Runtime | Docker, Dockerfile ở gốc, giai đoạn cloud | Static Site, thư mục gốc `frontend` |
| Build | Docker build từ ngữ cảnh gốc | `npm ci && npm run build` |
| Phục vụ | Uvicorn tại `0.0.0.0:$PORT` | Xuất bản `./dist` trong thư mục frontend |
| Health check | `/health` | Thử GET trang và tải tài nguyên |
| Tự triển khai | `autoDeployTrigger: commit` | `autoDeployTrigger: commit` |

## Cấu hình và phát hành

1. Với dự án đang chạy, mở Blueprint trong Render Dashboard và kiểm tra repo, nhánh, đường dẫn `render.yaml` và gói Free. Không cần tạo thêm dịch vụ. Nếu dựng lại trong một workspace khác, chọn New → Blueprint, cấp quyền GitHub chỉ cho kho dự án và kiểm tra danh sách tài nguyên trước khi đồng bộ.
2. Đối chiếu biến ở mục Environment của từng dịch vụ với bảng bên dưới. Giá trị công khai được khai báo trong Blueprint để có thể tái lập. Dự án không cần token để suy luận. Nếu có khóa riêng trong tương lai, chỉ đặt ở backend qua Environment của Render, không ghi vào Git, log hoặc biến Vite.
3. Tên miền có thể được Render thêm hậu tố khi dựng bản khác. Khi đó cập nhật **cả hai URL** theo tên miền thực, không thêm đường dẫn hay dấu / cuối origin, sau đó build lại frontend. CORS chỉ cho phép origin đã chọn.
4. Khi thay đổi được đưa vào `main`, Render tự triển khai lại. Nếu tệp Blueprint thay đổi, xem quá trình đồng bộ trong trang Blueprint. Kiểm tra SHA và trạng thái Deployed của cả hai dịch vụ. Không cần GitHub Actions.
5. Mở website và gọi health, thử trực tiếp API lẫn giao diện. Trang web do Static Site phục vụ. Địa chỉ gốc của backend chuyển hướng sang Static Site, còn `/docs`, `/health` và `/api/*` vẫn do FastAPI phục vụ.

| Biến | Giá trị đang dùng | Ý nghĩa |
|---|---|---|
| `FRONTEND_ORIGIN` | `https://mmt-yolo-web-taidum.onrender.com` | Origin duy nhất được phép đọc phản hồi ở backend. |
| `MODEL_NAME` | `yolov8n.pt` | Trọng số nano được đưa vào image khi build. |
| `MAX_IMAGE_MB`, `MAX_VIDEO_MB` | `10`, `25` | Giới hạn MiB. Chỉ giảm trong phạm vi từ 1 đến trần tương ứng. |
| `DEFAULT_CONFIDENCE` | `0.25` | Giá trị mặc định của API và giao diện qua `/api/config`. |
| `PORT` | Nền tảng cung cấp, mặc định 10000 | Cổng nội bộ của API. Trình duyệt dùng HTTPS 443. |
| `NODE_VERSION` | `22.22.0` | Chỉ dùng để build frontend. |
| `VITE_API_URL` | `https://mmt-yolo-lab.onrender.com` | Được đưa vào JavaScript lúc build. Ai truy cập web cũng đọc được. |

## Kiểm tra sau phát hành

```sh
API=https://mmt-yolo-lab.onrender.com
WEB=https://mmt-yolo-web-taidum.onrender.com
curl -fsSi "$API/health"
curl -sSi -X OPTIONS -H "Origin: $WEB" -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: x-confidence' "$API/api/detect/image"
python3 scripts/check_demo.py "$API" --frontend "$WEB"
```

Thử nghiệm tốn CPU nhất là POST video. Chỉ gửi một lượt mỗi lần, không lặp liên tục. `/health` phản ánh dịch vụ sẵn sàng sau khởi động. Kiểm tra thêm POST mới xác nhận được đường nhận diện. Khi POST trả lỗi, kiểm tra thẻ Network và log ứng dụng tại cùng thời điểm.

## Nếu phiên bản mới gặp lỗi

- Xác định lỗi thuộc frontend, API hay biến môi trường. Ghi lại commit và bản phát hành tốt gần nhất của cả hai dịch vụ.
- Nếu Dashboard cho phép, trong Events của dịch vụ chọn bản thành công hợp lệ và thực hiện **Rollback**. [Hướng dẫn của Render](https://render.com/docs/rollbacks) nêu rằng rollback có thể tắt tự động triển khai và không ghi đè cấu hình đã lưu. Soát lại cấu hình và bật lại Auto-Deploy sau khi sửa.
- Nếu bản cũ không còn sẵn hoặc cần phục hồi đồng bộ cả hai dịch vụ, dùng `git revert` với commit gây lỗi trên nhánh chính đã cập nhật. Xem kỹ thay đổi, chạy pytest và Compose, rồi push bản sửa. Không ghi đè lịch sử Git. Kiểm tra cả `render.yaml` nếu lỗi nằm ở hạ tầng.
- Xác minh lại 200 từ health và OPTIONS, ảnh có khung, video phát được và hai URL trỏ đúng môi trường.

## Giới hạn tài nguyên

[Render Free](https://render.com/docs/free) có thể ngủ sau 15 phút không có yêu cầu. Thức dậy và nạp model tốn thời gian, nên mở trước khi bảo vệ vài phút. Static Site và Web Service dùng chung hạn mức băng thông và phút build. Không cần thêm thẻ, đổi gói hoặc chạy tác vụ giữ dịch vụ thức. Nếu hết hạn mức hãy chờ chu kỳ miễn phí kế tiếp.

API dùng CPU, đặt một luồng cho các thư viện tính toán trên cloud, giới hạn 26 MiB cho thân multipart và một lượt nhận diện tại một thời điểm. Kết quả MP4 lưu trong RAM cho tới khi trả về. UploadFile được đóng trong khối finally, không lưu lịch sử. Đĩa cloud là tạm thời. Giới hạn thời lượng, số khung và độ phân giải giúp giảm nguy cơ hết bộ nhớ và timeout. `proxy_read_timeout 180s` thuộc Nginx của Compose, không phải cam kết thời hạn từ Render.
