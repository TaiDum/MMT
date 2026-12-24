# Tự đánh giá cá nhân

**Nguyễn Đức Tài · 20233628 · Mạng máy tính**

Em chọn triển khai một ứng dụng phát hiện đối tượng với hai đầu vào là ảnh và video ngắn. Em dùng Codex để hỗ trợ viết mã, chạy kiểm thử, thiết lập Docker và Render, phân tích dữ liệu đo và soạn tài liệu. Trong quá trình làm, em chọn lưu mã ở kho GitHub riêng tư và giới hạn triển khai ở gói miễn phí. Khi có đề đầy đủ, em đối chiếu sản phẩm với các yêu cầu về API, cách tách frontend và backend, kiểm thử và bằng chứng mạng.

Một tình huống em gặp trực tiếp là chọn ảnh ở ngưỡng 50% trên trang localhost. Ảnh xem trước vẫn hiện nhưng ứng dụng báo không kết nối được API. Khi đối chiếu với kết quả thử CORS, em thấy việc xem trước chỉ cần dữ liệu cục bộ. Bước nhận diện lại cần trình duyệt gửi yêu cầu đến máy chủ. Trong lần tắt CORS để làm thí nghiệm, yêu cầu OPTIONS bị từ chối trước khi gửi POST. Khi cho phép đúng origin, ảnh mẫu được xử lý ở cùng ngưỡng.

Điều em rút ra là mỗi quan sát chỉ chứng minh một phần của hệ thống. Health check thành công chưa đảm bảo frontend vào được backend. Thời gian chờ cũng không thể quy hết cho mạng. Với clip mẫu trên cloud, trình duyệt chờ 52,9 giây, riêng các lượt dự đoán đã chiếm 44,14 giây. Em cần tiếp tục luyện đọc gói tin, giải thích tác động của NAT và TLS, đồng thời so sánh nhiều lần đo trước khi đánh giá hiệu năng. Một thử nghiệm tiếp theo là giảm số khung phải dự đoán rồi kiểm tra xem mô hình có bỏ sót thêm đối tượng chuyển động nhanh hay không.
