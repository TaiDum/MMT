# Mở bằng chứng bằng Wireshark

Hai tệp được bắt trong máy Linux của dự án ngày 24/12/2026. Chỉ dùng ảnh xe buýt mẫu. Tên khi gửi là `20233628_test.jpg`. Xem [phân tích và lệnh kiểm tra](../NETWORK.md).

| Tệp | Phạm vi đã lọc | Bộ lọc hiển thị |
|---|---|---|
| [week2.pcapng](week2.pcapng) | 48 gói của một luồng TCP, Nginx tới FastAPI | `tcp.flags.syn == 1 || frame.number == 3 || http` |
| [week3.pcapng](week3.pcapng) | 286 gói, chỉ truy vấn DNS và kết nối TLS của lần gửi ảnh | `dns || tcp.flags.syn == 1 || frame.number == 5 || tls.handshake.type == 1 || tls.handshake.type == 2` |

**Tuần 2.** Ở gói 19, mở MIME Multipart để kiểm tra filename. Theo dõi luồng TCP đến phản hồi 200 tại gói 44. Nếu Wireshark chưa nhận HTTP, dùng Decode As cho cổng 8000 và bật ghép đoạn TCP.

**Tuần 3.** Mở ClientHello tại gói 7, tìm phần mở rộng server_name. TLS che tên ảnh cùng nội dung POST. Phần chú thích tệp ghi lại tên đã dùng trong lệnh gửi để đối chiếu với [biên bản tải lên](../docs/measurements/tls-packets.txt). Chú thích nằm ngoài payload mạng. Không nộp khóa phiên TLS.

Chỉ bắt lưu lượng của bản thân trên hạ tầng được phép. Trước khi chia sẻ, kiểm tra lại Endpoints và Conversations, loại lưu lượng ngoài bài. Chỉ gửi các tệp trong phạm vi môn học.
