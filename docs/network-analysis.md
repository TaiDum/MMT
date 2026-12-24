# Đường đi dữ liệu và cách kiểm chứng

Xem [sơ đồ tổng thể](../README.md#kiến-trúc) và [15 câu trả lời theo tuần](../NETWORK.md). Các số dưới đây thuộc bản hai dịch vụ triển khai ngày 24/12/2026.

## 1. Ba đường đi của một lần nhận diện

| Môi trường | Giao diện | Yêu cầu nhận diện |
|---|---|---|
| Phát triển trực tiếp | Vite ở `http://localhost:5173` | React gọi HTTP đến `localhost:8000` nếu đặt VITE_API_URL, có CORS. Khi bỏ biến này, Vite chuyển tiếp cùng origin. |
| Compose | Nginx ở `http://127.0.0.1:8080` | Cổng Mac được Lima chuyển tiếp vào Linux, DNAT đến frontend 8080. Nginx phân giải backend rồi mở kết nối HTTP tới 8000. |
| Cloud | Static Site phát hành các tệp React qua HTTPS 443 | Trình duyệt gọi miền API qua HTTPS 443. Render chuyển tiếp HTTP đến FastAPI ở `0.0.0.0:$PORT`. |

```mermaid
sequenceDiagram
  participant B as Trình duyệt
  participant DNS as DNS
  participant S as Render Static Site
  participant E as Render HTTPS
  participant A as FastAPI
  participant Y as YOLOv8n
  B->>DNS: Tra tên frontend và API (DNS 53 trong phép đo)
  DNS-->>B: A hoặc CNAME và A
  B->>S: HTTPS 443 GET trang và mẫu
  S-->>B: HTML, JavaScript, CSS, JPG hoặc MP4
  B->>E: HTTPS 443 OPTIONS khi cần preflight
  E->>A: HTTP PORT kiểm tra Origin
  A-->>E: Quyền CORS
  E-->>B: 200 và Access-Control-Allow-Origin
  B->>E: HTTPS 443 POST multipart, X-Confidence
  E->>A: HTTP PORT chuyển tiếp
  A->>Y: Gọi Python trên CPU, không có socket
  Y-->>A: Khung, lớp và điểm
  A-->>E: JSON hoặc MP4 có header thống kê
  E-->>B: HTTPS 443 phản hồi
```

Tệp ngoài máy chỉ rời trình duyệt khi người dùng gửi. Nút chọn tệp tạo bản xem trước cục bộ. Nút thử mẫu tạo thêm GET để tải tệp. CORS kiểm soát việc đọc phản hồi trong trình duyệt. DNS dùng để tra cứu tên và không vận chuyển nội dung ảnh.

## 2. Tái hiện thí nghiệm

Trên Linux chạy Docker Compose, thêm `sudo` cho các lệnh Docker nếu hệ thống yêu cầu. Không công bố cổng của backend. Khi chạy bản thí nghiệm trực tiếp trên cổng 8000, dùng một tiến trình riêng không trùng cổng.

```sh
docker network inspect mmt_default
docker compose exec -T frontend getent hosts backend
docker compose exec -T frontend cat /etc/resolv.conf
docker compose ps
sudo iptables -t nat -L -n | grep 8080
pid=$(docker inspect -f '{{.State.Pid}}' "$(docker compose ps -q backend)")
sudo nsenter -t "$pid" -n ss -ltnp
```

`nsenter` dùng tiện ích ss của máy Linux trong không gian mạng của container, vì image tối giản không cài bộ iproute2. Để thử bind, dùng cùng image với `--host 127.0.0.1` ở một container thử riêng trên mạng `mmt_default`. [Kết quả](measurements/bind.txt) giữ dịch vụ gốc chạy ở 0.0.0.0 để đối chiếu.

<a id="thu-nghiem-20-mb"></a>

## 3. Thí nghiệm 20 MB

Từ thư mục gốc, tạo bản sao MP4 có một hộp free ở cuối. Hình ảnh, thời lượng và số khung không đổi. Giới hạn truyền được tính theo kích thước tệp trong khi CPU vẫn xử lý clip 6 giây. Để tái hiện phép đo gốc hãy dùng API trên cổng 8000.

```sh
python3 - <<'PY'
from pathlib import Path
from struct import pack
video = Path('frontend/public/bus-demo.mp4').read_bytes()
padding = 20_000_000 - len(video)
assert padding >= 8
Path('/tmp/mmt-20MB.mp4').write_bytes(video + pack('>I4s', padding, b'free') + bytes(padding - 8))
PY
curl -sS -D - -o /dev/null -w 'total %{time_total} s\n' -F 'file=@/tmp/mmt-20MB.mp4' http://localhost:8000/api/detect/video
```

**[Lần đo có kiểm soát](measurements/http-local.txt)** cho thấy 5 623,5 ms dự đoán so với 6,1016 giây tổng. Không sử dụng kết quả này để suy ra mọi MP4 20 MB sẽ có cùng thời gian.

## 4. Phạm vi bắt gói

Chỉ thực hiện trên máy và ứng dụng của nhóm. Chọn ảnh mẫu không chứa dữ liệu cá nhân. Lần đo dùng bản sao `20233628_test.jpg`. Tên trong lệnh upload phải được đặt **trước** khi gửi.

**Tuần 2.** Lấy tên bridge từ 12 ký tự đầu của ID mạng Compose. Đối chiếu IP thực tế bằng inspect. Bắt trên bridge trong thời gian ngắn, giới hạn hai IP và cổng backend. Ở terminal khác, POST ảnh đến frontend. Dừng tcpdump ngay khi có kết quả.

```sh
cp frontend/public/bus.jpg /tmp/20233628_test.jpg
br=br-$(docker network inspect mmt_default -f '{{.Id}}' | cut -c 1-12)
sudo tcpdump -i "$br" -s 0 -w /tmp/mmt2.pcap 'tcp port 8000 and host 172.18.0.2 and host 172.18.0.3'
# Terminal khác
curl -fsS -F 'file=@/tmp/20233628_test.jpg' http://127.0.0.1:8080/api/detect/image -o /tmp/mmt2.json
```

Dùng `tshark -r /tmp/mmt2.pcap -Y 'http.request.method=="POST"' -T fields -e tcp.stream` để tìm số luồng mong muốn. Xuất riêng luồng đó bằng bộ lọc `tcp.stream == N`, chọn định dạng pcapng để loại các lượt health và kết nối khác. Kiểm tra bằng [Wireshark](../network/README.md).

**Tuần 3.** Máy khách Ubuntu Lima dùng eth0, IP 192.168.5.15 và DNS 192.168.5.2. Đây là giá trị của lần đo, có thể khác trên máy khác. Cổng nguồn 49762 và 49763 được chọn riêng cho hai lệnh. Không bắt toàn bộ lưu lượng HTTPS của máy.

```sh
sudo tcpdump -i eth0 -s 0 -w /tmp/mmt3.pcap '(udp port 53 and udp port 49762 and host 192.168.5.2) or (tcp port 443 and tcp port 49763)'
# Terminal khác
name=mmt-yolo-lab.onrender.com
dig -b 192.168.5.15#49762 @192.168.5.2 +noall +answer "$name" A > /tmp/mmt3-dns.txt
addr=$(awk '$4=="A" {print $5; exit}' /tmp/mmt3-dns.txt)
curl -4 --http2 --local-port 49763 --resolve "$name:443:$addr" -H 'Origin: https://mmt-yolo-web-taidum.onrender.com' -H 'X-Confidence: 0.25' -F 'file=@/tmp/20233628_test.jpg' "https://$name/api/detect/image" -o /tmp/mmt3.json
```

Dừng bắt ngay sau phản hồi. Chuyển định dạng với `editcap -F pcapng /tmp/mmt3.pcap /tmp/mmt3.pcapng` và kiểm tra Conversations trước khi nộp. Không cần giải mã TLS. [Biên bản tải lên](measurements/tls-packets.txt) ghi lại tên mẫu cùng kết quả.

## 5. Đọc các số đo

- [Hai tên miền](measurements/dns.txt) và [chứng chỉ, CORS, lỗi kích thước](measurements/render-http.txt) được kiểm tra riêng với dig và curl. [Log Render](measurements/render-log.txt) đã ẩn địa chỉ máy khách.
- [Kiểm tra Compose và bản cloud chạy với PORT 10001](measurements/compose-check.txt) xác nhận hai container healthy, UID 10001 và ứng dụng nhận ảnh lẫn video trong phép thử giới hạn 1 CPU, 512 MiB. [Bản Docker](measurements/docker.txt) minh họa phiên HTTP nội bộ. [Ảnh chụp ngưỡng 50%](anh-50.jpg) thuộc bản phát triển. Các lần thử trên cloud dùng [ảnh](anh-render.jpg) và [video](video-render.jpg) ở 25%.
- [Kết quả chạy lại Compose](measurements/current-compose.json) gồm thống kê video và các ca nhập sai. Các tệp JSON đo ngày 22/12/2026 trong `measurements` và `browser.log` là số liệu lịch sử trước khi tách Static Site. Chúng không mô tả kiến trúc cuối. Các tệp TXT ngày 24/12/2026 được dùng trong NETWORK.md.
