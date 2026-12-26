# Phân tích mạng của YOLO Lab

**Nguyễn Đức Tài · 20233628 · Mạng máy tính**

Các phép đo ngày 24/12/2026 dùng máy Mac, máy ảo Linux Lima và hai dịch vụ Render. Thời gian trong log có cả UTC và UTC+7. Số liệu thuộc từng lượt thử độc lập. Mã và Blueprint tương ứng commit [d193d84](https://github.com/TaiDum/MMT/commit/d193d84f3030aae80cfb09760982875271588950).

[Kiến trúc](docs/network-analysis.md) · [Hai tệp Wireshark](network/) · [Dữ liệu đo](docs/measurements/) · [Kiểm thử](docs/measurements/pytest.txt)

## Tuần 1 · Trình duyệt và FastAPI

### 1. HTTP mang ảnh như thế nào và dịch vụ lắng nghe ở đâu?

Trong Linux, em chạy FastAPI trên loopback cổng 8000 bằng image backend với `--network host`, tách khỏi Compose. Máy ảo chuyển tiếp cổng để máy Mac cũng truy cập được. Em đổi tên bản sao ảnh mẫu trước khi gửi.

```sh
cp frontend/public/bus.jpg 20233628_test.jpg
curl -v -F 'file=@20233628_test.jpg' http://localhost:8000/api/detect/image -o /tmp/ket-qua.json
ss -ltnp | grep :8000
```

| Quan sát | Ý nghĩa |
|---|---|
| `POST /api/detect/image HTTP/1.1` | Trình duyệt hoặc curl gửi dữ liệu cần xử lý trong thân yêu cầu. |
| `Content-Type: multipart/form-data; boundary=------------------------c11olx2Jyf06NCGvymMmdk` | Mỗi phần có tên và có thể có tên tệp, kiểu nội dung. Boundary đánh dấu ranh giới để FastAPI đọc đúng trường `file`. Mỗi lần chạy có thể khác. |
| `Content-Length: 137626` | 137 419 byte ảnh và 207 byte bao multipart trong lần này, chưa tính header HTTP hay TCP/IP. |
| `HTTP/1.1 200 OK` | Yêu cầu thành công, trả JSON. |
| `127.0.0.1:8000 LISTEN` | Chỉ nghe loopback IPv4 trong môi trường thử. curl thử `::1` trước, sau đó kết nối thành công tới IPv4. |

[Bằng chứng từ curl, ss và kết quả nhận diện](docs/measurements/http-local.txt). Trong Compose, backend nghe `0.0.0.0:8000` để nhận kết nối từ container khác.

### 2. Vì sao máy chủ trả 200 nhưng trang web vẫn không đọc được?

Origin gồm giao thức, host và cổng. `http://localhost:5173` và `http://localhost:8000` khác cổng. Nếu JavaScript gọi thẳng sang API, trình duyệt kiểm tra [CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS). Khi thử tắt CORS, GET đơn giản tới `/api/config` vẫn trả 200 nhưng thiếu `Access-Control-Allow-Origin` nên mã JavaScript không đọc được nội dung.

POST của ứng dụng dùng header `X-Confidence`. Khi tắt CORS, trình duyệt hỏi trước bằng OPTIONS, nhận 405 rồi dừng trước khi gửi ảnh. Khi bật lại đúng origin, OPTIONS trả 200 và ảnh được xử lý. Dùng Vite proxy với đường dẫn tương đối sẽ tránh cuộc gọi khác origin ở chế độ mặc định.

Để so sánh trực tiếp mà vẫn giữ cổng 8000 hoạt động, em chạy thêm một bản cùng image ở 8001 với `FRONTEND_ORIGIN=""`. Hai lệnh curl đều nhận 200. Trong [ảnh DevTools Eruda](docs/cors-local.jpg), trang ở 5173 chỉ đọc được phản hồi từ 8000. [Log đối chiếu hai cổng và lần lỗi 405](docs/measurements/cors-local.txt) · [ảnh thử lại 50%](docs/anh-50.jpg).

![Hai kết quả trên cùng một trang khi tắt và bật CORS](docs/cors-local.jpg)

### 3. Đổi đuôi văn bản thành JPG và vượt dung lượng cho kết quả gì?

| Ca thử | Mã cuối | Lý do |
|---|---|---|
| Tệp văn bản `fake.jpg`, khai MIME JPEG | 415 | Bộ giải mã không nhận được ảnh hợp lệ. Đuôi và MIME chỉ là thông tin do client khai báo. |
| `over.jpg` dài 11 MiB | 413 | Server đọc tối đa giới hạn 10 MiB cộng một byte để phát hiện vượt giới hạn trước khi giải mã. |
| MP4 rỗng | 422 | Đúng trường tệp nhưng không có dữ liệu để xử lý. |

`100 Continue` có thể xuất hiện trước phản hồi cuối khi curl đề nghị gửi thân lớn. Sau các lỗi, `/health` vẫn trả 200. [Lần gửi hai tệp ảnh](docs/measurements/http-local.txt) · [script kiểm tra cả tệp rỗng](scripts/check_demo.py) · [kiểm thử backend](docs/measurements/pytest.txt).

### 4. Tải lên video 20 MB mất bao lâu so với YOLO?

Tính theo MB thập phân, 20 000 000 byte × 8 = 160 000 000 bit. Nếu bỏ qua trễ lan truyền, chi phí giao thức và truyền lại, thời gian bằng số bit chia tốc độ hữu dụng.

| Đường lên | Thời gian gửi lý tưởng | So với 5,6235 giây dự đoán |
|---|---:|---|
| 10 Mb/s | 16 giây | Tải lên lâu hơn khoảng 10,38 giây. |
| 100 Mb/s | 1,6 giây | YOLO lâu hơn khoảng 4,02 giây. |

Em thêm một hộp `free` hợp lệ vào MP4 mẫu để có đúng 20 MB mà vẫn giữ 6 giây hình ảnh. Server xử lý 60 khung. Header `X-Inference-Ms: 5623.5` cộng các lần gọi predict. Tổng thời gian thực trên loopback là 6,1016 giây, thân multipart có 20 000 212 byte. Hai tốc độ trong bảng là giả định của đề. Dung lượng MP4 không quyết định số khung hoặc chi phí YOLO.

[Đầu ra wc và curl](docs/measurements/http-local.txt) · [cách tái hiện](docs/network-analysis.md#thu-nghiem-20-mb).

## Tuần 2 · Mạng Docker

### 1. Các IP nằm trong subnet nào? Vì sao hai máy có thể dùng cùng dải?

Theo [docker network inspect](docs/measurements/docker.txt), bridge `mmt_default` có subnet `172.18.0.0/16`, gateway `172.18.0.1`, backend `172.18.0.2` và frontend `172.18.0.3`. Dải này thuộc khối riêng `172.16.0.0/12` theo [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html#section-3). Hai bridge trên hai máy biệt lập có miền chuyển tiếp riêng. Nếu kết nối hai mạng trùng dải bằng định tuyến hoặc VPN thì phải xử lý xung đột.

### 2. Tên backend được phân giải ở đâu?

Trong frontend, `getent hosts backend` trả `172.18.0.2`. `/etc/resolv.conf` chỉ đến DNS nội bộ Docker `127.0.0.11`. Nginx kết nối tới `backend:8000`. Nếu dùng `localhost:8000`, TCP sẽ tìm tiến trình ở loopback của chính frontend. Khi tạo lại container, IP có thể đổi, tên service vẫn dùng được.

[Bằng chứng DNS và cấu hình mạng](docs/measurements/docker.txt) · [cấu hình Compose](compose.yaml) · [tài liệu Docker](https://docs.docker.com/compose/how-tos/networking/).

### 3. React chạy ở đâu? Tại sao cần proxy?

Node build mã React. Nginx phục vụ HTML, CSS, JavaScript và trình duyệt chạy React. Trình duyệt tải trang ở `http://127.0.0.1:8080` rồi gọi `/api/detect/image` trên cùng origin. Nginx chuyển tiếp tới `http://backend:8000` qua kết nối TCP khác. Trình duyệt không cần phân giải tên riêng của Docker hoặc mở cổng backend ra ngoài.

[React gọi fetch](frontend/src/main.jsx) · [Cấu hình proxy_pass](frontend/default.conf.template) · [POST thực tế ở bridge](docs/measurements/docker.txt).

### 4. Luật DNAT nào được tạo? Đổi backend sang 127.0.0.1 thì sao?

`docker compose ps` chỉ có `127.0.0.1:8080->8080/tcp` ở frontend. `8000/tcp` của backend là cổng nội bộ. Trong máy ảo Linux, `sudo iptables -t nat -L -n` cho kết quả dưới đây.

```text
DNAT tcp -- 0.0.0.0/0 127.0.0.1 tcp dpt:8080 to:172.18.0.3:8080
```

Đích đổi từ loopback cổng 8080 sang IP frontend cổng 8080. Số cổng trong và ngoài ở ví dụ này bằng nhau. Nếu ánh xạ 8080 sang 80 thì số cổng đích cũng đổi. Conntrack giữ trạng thái để dịch chiều về. Việc Nginx tạo kết nối tiếp theo tới 8000 là bước riêng ở tầng ứng dụng.

Em dùng bản sao của backend trong cùng bridge để giữ dịch vụ chính ổn định. `ss` ở bản sao ghi `127.0.0.1:8000`. Health check chạy bên trong gọi được loopback nên vẫn healthy. Từ frontend kết nối tới `172.18.0.4:8000` bị từ chối. Bản gốc bind `0.0.0.0:8000` vẫn nhận được yêu cầu từ frontend.

[Luật và địa chỉ lắng nghe](docs/measurements/docker.txt) · [Thử bind loopback](docs/measurements/bind.txt).

### 5. Gói nào chứng minh Nginx gửi ảnh đến FastAPI?

[week2.pcapng](network/week2.pcapng) chứa 48 gói TCP đã lọc trên `br-11d43bcc32dd`. [TShark giải mã các gói](docs/measurements/docker.txt).

| Gói | Quan sát |
|---|---|
| 1, 2, 3 | SYN từ `172.18.0.3:35878` tới `172.18.0.2:8000`, SYN-ACK chiều về, rồi ACK. |
| 19 | Sau khi ghép đoạn, Wireshark nhận ra `POST /api/detect/image HTTP/1.0`. Phần multipart có `filename="20233628_test.jpg"`. |
| 44 | `HTTP/1.1 200 OK`, kiểu `application/json`. JSON báo một xe buýt và bốn người. |

Không thấy truy vấn DNS trong luồng này. Phạm vi thu trên bridge giới hạn ở cổng TCP 8000, còn Docker có DNS riêng ở loopback và Nginx có thể phân giải từ lúc khởi động. Không thể suy ra Docker không dùng DNS chỉ từ tệp này.
## Tuần 3 · Internet và Render

### 1. Hai tên miền có bản ghi gì? IP thuộc máy nào?

`dig +noall +answer <tên miền> A` trên Mac trả [chuỗi bản ghi sau](docs/measurements/dns.txt). TTL đo theo giây tại lúc truy vấn.

| Tên miền | CNAME thứ nhất | CNAME thứ hai | Hai bản ghi A |
|---|---:|---:|---|
| `mmt-yolo-web-taidum.onrender.com` | 300 | 288 | `216.24.57.16` và `216.24.57.18`, TTL 253 |
| `mmt-yolo-lab.onrender.com` | 300 | 15 | `216.24.57.18` và `216.24.57.16`, TTL 82 |

Cả hai tên trỏ qua `gcp-us-west1-1.origin.onrender.com` rồi `gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net`. Đây là IP tiếp nhận công khai dùng chung. Cùng IP vẫn có hai origin vì hai hostname khác nhau. Tên CNAME qua CDN, header `server: cloudflare` và việc [Render kết thúc TLS ở bộ cân bằng tải](https://render.com/docs/web-services) giải thích vì sao không thể dùng số IP để đếm hay xác định container.

Lần bắt gói trong Ubuntu dùng DNS chuyển tiếp của Lima. Máy trả thẳng hai bản ghi A với TTL 0. Đây là hai lần đo ở hai resolver khác nhau.

### 2. HTTPS thương lượng gì? Có bao nhiêu RTT trước HTTP?

[Lệnh curl -v tới /health](docs/measurements/render-http.txt) từ Ubuntu nhận HTTP/2 200. TLS 1.3 dùng `TLS_AES_256_GCM_SHA384`. ALPN chọn `h2`. Chứng chỉ có CN `onrender.com`, tổ chức cấp Google Trust Services, WE1. Hiệu lực từ 19/11/2026 21:53:13 đến 17/02/2027 22:53:10 GMT. Các số liệu có thể thay đổi khi gia hạn.

Khi đã có IP, kết nối mới thông thường cần 1 RTT cho TCP và 1 RTT cho [bắt tay TLS 1.3 đầy đủ](https://www.rfc-editor.org/rfc/rfc8446.html#section-2), tức khoảng 2 RTT trước khi gửi HTTP. Giả định không dùng 0-RTT, không mất gói, không có HelloRetryRequest và không dùng lại kết nối. RTT là thời gian đi và về, không phải số gói truyền.

### 3. Tại sao trên cloud cần CORS? OPTIONS kiểm tra gì?

Trang React chạy ở `https://mmt-yolo-web-taidum.onrender.com`, API ở `https://mmt-yolo-lab.onrender.com`. React gửi `X-Confidence` để chọn ngưỡng. Vì header này nằm ngoài danh sách an toàn của CORS, trình duyệt gửi [preflight](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request) trước POST nếu chưa có kết quả được lưu. Multipart đơn thuần có thể không cần preflight.

| Header | Giá trị quan sát |
|---|---|
| Origin | `https://mmt-yolo-web-taidum.onrender.com` |
| Access-Control-Request-Method | `POST` |
| Access-Control-Request-Headers | `x-confidence` |
| Access-Control-Allow-Origin | `https://mmt-yolo-web-taidum.onrender.com` |
| Access-Control-Allow-Methods | `GET, POST` |
| Access-Control-Allow-Headers | `Accept, Accept-Language, Content-Language, Content-Type, X-Confidence` |
| Access-Control-Max-Age | `600` giây |

[Log Render](docs/measurements/render-log.txt) ghi OPTIONS lúc 11:40:18 và POST ảnh lúc 11:40:20, đều 200. Với video, OPTIONS lúc 11:40:26 và POST hoàn tất lúc 11:41:19. [Phép thử header bằng curl](docs/measurements/render-http.txt) nhận 200 với origin đúng và 400 khi thử `https://example.org`. Phản hồi video cho phép JavaScript đọc `X-Video-Summary` và `X-Inference-Ms`. CORS không ngăn client ngoài trình duyệt tự gửi POST.

[Ảnh Chrome DevTools → Network](docs/preflight.jpg) ghi trực tiếp yêu cầu OPTIONS do JavaScript trên Static Site tạo ra lúc 22:21:39 ngày 26/12/2026 (UTC+7). Yêu cầu dùng HTTP/2 đến `216.24.57.16:443`, có trạng thái 200 OK và các header CORS trong bảng. Chrome ghi thời gian preflight khoảng 239 ms. POST ảnh tiếp theo cũng trả 200, giao diện hiển thị 6 đối tượng với thời gian suy luận 1 390,4 ms và tổng thời gian phía trình duyệt 2 698 ms. Ảnh được cắt phần DevTools để bỏ thông tin hồ sơ Chrome.

![Chrome DevTools ghi OPTIONS và Access-Control-Allow của API Render](docs/preflight.jpg)

Để xem trực tiếp, mở DevTools → Network ở cửa sổ riêng tư mới, chọn All và bỏ bộ lọc ẩn preflight nếu có. Nhận diện ảnh mẫu, mở hàng OPTIONS và so sánh Request Headers với Response Headers. Nếu chỉ có POST, có thể kết quả preflight vẫn còn được lưu.

### 4. Tách các pha DNS, TCP, TLS và thời gian chờ như thế nào?

Em đo hai lượt GET `/health`, mỗi lượt chạy một tiến trình curl mới. Mốc curl là giá trị cộng dồn tính từ lúc bắt đầu. Lấy `time_namelookup` cho DNS, `time_connect − time_namelookup` cho TCP, `time_appconnect − time_connect` cho TLS, `time_starttransfer − time_appconnect` cho khoảng chờ sau TLS và `time_total − time_starttransfer` cho thời gian đọc phần còn lại.

```sh
curl -sS -o /dev/null -w '%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{response_code}\n' https://mmt-yolo-lab.onrender.com/health
```

[Dữ liệu gốc của hai lần curl trên Mac](docs/measurements/cold-warm.txt). Sau lượt video hoàn thành lúc 11:41:19 (UTC+7), em ngừng gửi yêu cầu thử nghiệm hơn 15 phút. Hai lần sau đều trả 200. Bảng dưới dùng mili giây.

| Lần đo | DNS | TCP | TLS | Chờ sau TLS | Đọc còn lại | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| Sau thời gian nghỉ | 31,679 | 33,350 | 39,229 | 26345,716 | 1,398 | 26451,372 |
| Gọi lại ngay | 12,284 | 25,896 | 35,427 | 635,367 | 0,245 | 709,219 |

Chênh lệch lớn nằm ở pha chờ sau TLS, tăng 25710,349 ms. Đây là dấu hiệu phù hợp với việc [Render Free thức dậy](https://render.com/docs/free) và ứng dụng cần nạp mô hình trước khi trả health. Khoảng chờ còn gồm truyền yêu cầu, chờ proxy và máy chủ. Không thể coi toàn bộ phần này là thời gian nạp YOLO.

### 5. Lỗi tệp quá lớn và clip quá dài do bên nào tạo?

| Thử nghiệm trên cloud | Mã | Dấu hiệu |
|---|---:|---|
| Ảnh 11 MiB | 413 | JSON chứa `Tệp ảnh vượt quá giới hạn 10 MiB.` |
| MP4 16 giây có luồng video | 422 | JSON chứa `Video phải dài từ 5 đến 15 giây.` |

Cả hai yêu cầu đều có `x-render-origin-server: uvicorn` và nội dung khớp với [main.py](backend/main.py) hoặc [video.py](backend/video.py). Quan trọng nhất là [log ứng dụng](docs/measurements/render-log.txt) ghi đúng hai mã tại 11:40:05 và 11:40:06. Vì vậy hai phản hồi này do ứng dụng tạo. Riêng header `server: cloudflare` chỉ xác nhận có trung gian. Nếu proxy từ chối trước khi chuyển tiếp thì có thể không có dòng POST ở ứng dụng và nội dung lỗi cũng khác.

[Header và body của hai lỗi, sau đó GET /health trả 200](docs/measurements/render-http.txt).

### 6. Đọc được gì trong gói tin khi tải ảnh qua HTTPS?

Ubuntu Lima đóng vai trò máy khách. Em bắt ở `eth0`, giới hạn đúng cổng nguồn 49762 cho DNS và 49763 cho HTTPS. Sau truy vấn A, curl dùng `--resolve` với IP vừa nhận trong khi giữ hostname khi bắt tay TLS. [week3.pcapng](network/week3.pcapng) có 286 gói. [TShark, lệnh tải và kết quả](docs/measurements/tls-packets.txt) ghi lại tên ảnh `20233628_test.jpg`, thân yêu cầu 137 626 byte, HTTP/2 200 và tổng 2,093 giây.

| Gói | Quan sát |
|---|---|
| 1, 2 | Truy vấn A của `mmt-yolo-lab.onrender.com` và hai IPv4 trong phản hồi. |
| 3, 4, 5 | SYN, SYN-ACK, ACK giữa `192.168.5.15:49763` và `216.24.57.16:443`. |
| 7 | ClientHello, SNI đúng tên miền API. |
| 9 | ServerHello. Dữ liệu ứng dụng về sau được mã hóa. |

Trong tuần 2, HTTP trên bridge để lộ phương thức, đường dẫn, tên tệp, ảnh và JSON cho bên có quyền đọc lưu lượng. Trong tuần 3, người quan sát thấy IP, cổng, thời điểm, chiều, độ dài gói và trong lần này còn thấy DNS cùng SNI. Không thể đọc trực tiếp POST, tên ảnh hay JSON trong bản bắt TLS. Tên tệp trong chú thích pcapng do người đo ghi lại riêng, không phải dữ liệu giải mã. Khi dùng DNS mã hóa hay [ECH](https://www.rfc-editor.org/rfc/rfc9849.html), các tín hiệu tên miền có thể ít hơn.

[Quy trình đo và phạm vi lọc](docs/network-analysis.md) · [Bộ lọc Wireshark](network/README.md).
