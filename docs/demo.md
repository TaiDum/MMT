# Kịch bản bảo vệ trong 10 phút

Mở [website](https://mmt-yolo-web-taidum.onrender.com/) và [health](https://mmt-yolo-lab.onrender.com/health) trước vài phút. Chuẩn bị Wireshark với hai tệp trong [network](../network/), [sơ đồ](../README.md#kiến-trúc), DevTools và Docker ở `127.0.0.1:8080` làm dự phòng. Dùng tệp mẫu, không đưa thông tin tài khoản hay ảnh riêng lên màn chiếu.

| Phút | Thao tác | Nội dung cần giải thích |
|---|---|---|
| 0–1 | Nêu bài toán, mở hai tên miền và health | Static Site cung cấp React. FastAPI nạp YOLO một lần và chạy bằng CPU. |
| 1–2 | Dùng Chọn ảnh để mở tệp mẫu đã tải về máy, nhận diện ở 25% | Chỉ GET /health, OPTIONS và POST. Giải thích trường file, JSON, nhãn tiếng Việt, điểm tin cậy và tọa độ. |
| 2–3 | Thử lại 50%, sau đó chuyển sang clip mẫu 6 giây | Ngưỡng thay đổi số khung giữ lại. Bắt đầu video sớm để trình bày trong lúc chờ. |
| 3–4 | Đi qua sơ đồ | DNS, bắt tay TCP, TLS, cổng HTTPS 443, proxy của Render và PORT. Đối chiếu với Nginx cổng 8080 và Docker DNS. |
| 4–5 | Phát hoặc tải MP4, đọc bảng đếm | Phân biệt lượt phát hiện ở nhiều khung với số cá thể. So sánh thời gian YOLO với tổng thời gian. |
| 5–6 | Mở week2.pcapng | Gói 1–3 bắt tay, 19 POST chứa tên ảnh, 44 phản hồi JSON. |
| 6–7 | Mở week3.pcapng | DNS 1–2, TCP 3–5, ClientHello 7 và ServerHello 9. TLS che phần thân HTTP. |
| 7–8 | Cho xem một lỗi hoặc giới hạn | Tệp 11 MiB trả 413, video 16 giây trả 422. Clip mẫu có lúc mất 52,9 giây. Có thể giảm số lượt dự đoán nhưng cần đánh giá bỏ sót. |
| 8–10 | Vấn đáp | Từng thành viên trả lời ít nhất một câu. Mở bằng chứng trước khi kết luận. |

## Câu hỏi dễ bị hỏi tiếp

1. **Vì sao đã thấy ảnh nhưng chưa kết nối được API?** Xem trước dùng URL blob trên máy. Để gọi khác origin, trình duyệt có thể cần OPTIONS. Kiểm tra Console và Network.
2. **Tại sao dùng tên backend được trong Nginx nhưng không dùng trong React?** Tên service được phân giải trong mạng Compose. React chạy bên ngoài mạng đó, trong trình duyệt.
3. **Bên trong gọi health được có đủ chưa?** Thử bind loopback vẫn healthy nhưng frontend không vào được. Phải thử qua Nginx và POST mẫu.
4. **Hai tên miền cùng trả một IP thì có cùng origin không?** Khác host vẫn khác origin. CDN có thể tiếp nhận nhiều tên trên cùng IP.
5. **Một POST có tương ứng một gói TCP không?** Dữ liệu có thể trải trên nhiều đoạn. Wireshark ghép luồng trước khi hiển thị HTTP.
6. **Tại sao số lượng video lớn hơn số người trên hình?** Bảng cộng mỗi lần phát hiện ở mỗi khung. Chưa có ID bám theo một cá thể.
7. **Thời gian trước byte đầu là thời gian YOLO?** Còn có kết nối, upload, chờ, giải mã và mã hóa. Header dự đoán chỉ đo các lần gọi model.predict.
8. **Nếu mạng mất giữa buổi?** Chuyển sang Compose và giải thích rõ đó là bản cục bộ. Dùng [log và số liệu đã lưu](measurements/render-log.txt) để minh họa cloud.

[15 câu theo đúng thứ tự trong đề](../NETWORK.md)
