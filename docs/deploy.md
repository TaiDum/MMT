# Triển khai YOLO Lab trên Render

[Mở YOLO Lab](https://mmt-yolo-lab.onrender.com/) · [Kiểm tra API](https://mmt-yolo-lab.onrender.com/api/health) · [Xem kết quả đo](network-analysis.md)

## Cấu hình

[render.yaml](../render.yaml) khai báo một Web Service Docker với `plan: free`, đường dẫn kiểm tra `/api/health` và tắt tự động triển khai khi có commit mới. Dùng [Blueprint của Render](https://render.com/docs/blueprint-spec) để đọc các trường này. Nếu dùng Dashboard để tạo dịch vụ thủ công, hãy chọn đúng gói Free trước khi xác nhận. Không nâng cấp tự động nếu tài nguyên không đủ.

[Dockerfile](../Dockerfile) dùng chung mã nguồn cho hai cách chạy. Compose chọn hai giai đoạn `frontend` và `backend`. Render dùng giai đoạn cuối `cloud`, chép bản build của React vào `/app/static`. [cloud.py](../backend/cloud.py) phục vụ tệp tĩnh và API cùng một origin, chạy một yêu cầu nhận diện tại một thời điểm. Cổng lấy từ `PORT`, mặc định `10000` theo [hướng dẫn Web Services](https://render.com/docs/web-services).

## Kiểm tra cục bộ

Trên máy có Docker CLI và Docker Engine, chạy từ thư mục gốc:

```sh
docker build --target cloud -t mmt-cloud:local .
docker run --rm --cpus=1 --memory=512m --memory-swap=512m -p 127.0.0.1:10000:10000 mmt-cloud:local
```

Trong terminal thứ hai, thử `python3 scripts/check_demo.py http://127.0.0.1:10000`. Dùng Ctrl+C trong terminal đầu để dừng. Các giới hạn trên dùng để thử trong môi trường ít tài nguyên. Hiệu năng trên Render có thể khác.

## Kiểm tra sau khi triển khai

Dịch vụ `mmt-yolo-lab` chạy trên Render Free từ nhánh `main` của kho riêng tư [TaiDum/MMT](https://github.com/TaiDum/MMT). Sau khi cập nhật mã ứng dụng, chọn **Manual Deploy → Deploy latest commit** trên trang dịch vụ và đợi trạng thái **Live**. Cấu hình Blueprint có thể được đồng bộ khi thay đổi `render.yaml`, nên hãy kiểm tra `plan: free` trước khi sửa tệp này. Các lệnh sau dùng chính hai tệp mẫu của dự án.

```sh
BASE=https://mmt-yolo-lab.onrender.com
dig +short "${BASE#https://}"
curl -fsS -i "$BASE/api/health"
curl -fsS -o /dev/null -w 'DNS %{time_namelookup}s | TCP %{time_connect}s | TLS %{time_appconnect}s | TTFB %{time_starttransfer}s | total %{time_total}s\n' "$BASE/api/health"
python3 scripts/check_demo.py "$BASE"
```

Các mốc thời gian của curl tính từ đầu yêu cầu. Có thể lấy hiệu giữa hai mốc liên tiếp để ước tính từng giai đoạn. Đo riêng lần đầu khởi động và lần gửi lại khi dịch vụ đã sẵn sàng. [Gói Free có thể tạm ngủ sau 15 phút không có lưu lượng đến](https://render.com/docs/free). Kiểm tra hạn mức build và băng thông trước khi chạy thử nhiều lần.

## Giới hạn demo

- Dịch vụ công khai cho phép người có URL gửi tệp mà không cần tài khoản. Chỉ dùng mẫu hoặc dữ liệu được phép chia sẻ. Mỗi lượt nhận diện bận có thể khiến yêu cầu khác nhận mã `429`.
- Nếu máy chủ thiếu RAM, thử clip nhỏ hơn và kiểm tra log. Không tự chuyển sang gói tính phí.
- Tệp MP4 trả về không kèm âm thanh. Các tệp kết quả cần được tải xuống nếu muốn giữ lại.
