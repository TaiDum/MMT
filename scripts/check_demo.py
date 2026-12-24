"""Kiểm tra giao diện và API bằng hai tệp mẫu. In số liệu HTTP dưới dạng JSON."""

import argparse
import base64
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tempfile

SAMPLES = Path(__file__).resolve().parents[1] / "frontend" / "public"


def check(ok, reason):
    if not ok:
        raise SystemExit(reason)


def request(base, route, status, mime, upload=None):
    fields = ["http_code", "http_version", "content_type", "size_upload",
              "size_download", "time_starttransfer", "time_total"]
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "response"
        headers = Path(tmp) / "headers"
        cmd = ["curl", "--dump-header", str(headers), "--silent", "--show-error", "--max-time", "200",
               "--output", str(output), "--write-out",
               "\n".join("%{" + key + "}" for key in fields)]
        if upload:
            cmd += ["--form", "file=@" + upload]
        values = subprocess.check_output(cmd + ["--url", base + route], cwd=SAMPLES, stdin=subprocess.DEVNULL, text=True)
        info = dict(zip(fields, values.splitlines()))
        body = output.read_bytes()
        for line in headers.read_text(encoding="latin1").splitlines():
            key, _, value = line.partition(":")
            if key.lower() == "x-video-summary":
                info["summary"] = json.loads(value)
    check(int(info["http_code"]) == status, f"{route} trả HTTP {info['http_code']}, cần {status}")
    check(info["content_type"].split(";")[0] == mime, f"{route} trả sai Content-Type")
    for field in ("size_upload", "size_download"):
        info[field] = int(info[field])
    for field in ("time_starttransfer", "time_total"):
        info[field] = float(info[field])
    check(len(body) == info["size_download"], f"{route} thiếu dữ liệu")
    return body, info


def run(base, decode, frontend=None):
    frontend = frontend or base
    report = {"base_url": base, "frontend": frontend, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    page, report["page"] = request(frontend, "/", 200, "text/html")
    check(b'id="root"' in page, "Không tìm thấy phần tử gốc của React")
    data, report["health"] = request(base, "/health", 200, "application/json")
    check(json.loads(data)["status"] == "ok", "Backend chưa sẵn sàng")

    for name, mime in [("bus.jpg", "image/jpeg"), ("bus-demo.mp4", "video/mp4")]:
        sample, _ = request(frontend, "/" + name, 200, mime)
        check(sample == (SAMPLES / name).read_bytes(), "Tệp mẫu bị thay đổi: " + name)

    data, image = request(base, "/api/detect/image", 200, "application/json", "bus.jpg")
    result = json.loads(data)
    labels = Counter(box["label"] for box in result["detections"])
    check(labels["bus"] and labels["person"], "Ảnh mẫu thiếu nhãn bus hoặc person")
    check(result["count"] == len(result["detections"]) and result["counts"] == labels, "Sai số lượng đối tượng")
    prefix, encoded = result["annotated_image"].split(",", 1)
    jpeg = base64.b64decode(encoded, validate=True)
    check(prefix == "data:image/jpeg;base64" and jpeg.startswith(b"\xff\xd8") and
          jpeg.endswith(b"\xff\xd9"), "Dữ liệu JPEG bị lỗi")
    image.update(labels=labels, inference_ms=result["inference_ms"])
    report["image"] = image

    clip, video = request(base, "/api/detect/video", 200, "video/mp4", "bus-demo.mp4")
    check(clip[4:8] == b"ftyp" and b"moov" in clip and b"mdat" in clip, "Thiếu dữ liệu MP4")
    summary = video.get("summary", {})
    check(summary.get("frames") == 60 and summary.get("inference_ms", 0) > 0, "Thiếu thời gian và số khung video")
    counts, peaks = summary.get("counts", {}), summary.get("peaks", {})
    check(set(counts) == set(peaks) and all(0 < peaks[k] <= v for k, v in counts.items()),
          "Bảng thống kê video không nhất quán")
    if decode:
        import av
        from PIL import Image

        with Image.open(BytesIO(jpeg)) as photo:
            photo.load()
            image["size"] = photo.size
        with av.open(BytesIO(clip)) as container:
            stream = container.streams.video[0]
            video.update(codec=stream.codec_context.name, fps=float(stream.average_rate),
                         seconds=float(stream.duration * stream.time_base),
                         frames=sum(1 for _ in container.decode(stream)),
                         size=[stream.width, stream.height], audio=len(container.streams.audio))
            check(video["codec"] == "h264" and video["fps"] == 10 and video["frames"] == 60
                  and video["seconds"] == 6 and not video["audio"], "Sai định dạng clip mẫu")
    report["video"] = video

    for key, route, filename, status in [
        ("invalid_image", "image", "bus-demo.mp4", 415),
        ("invalid_video", "video", "bus.jpg", 415),
        ("empty_video", "video", "-;filename=empty.mp4", 422),
    ]:
        data, report[key] = request(base, "/api/detect/" + route, status, "application/json", filename)
        check(json.loads(data).get("detail"), "Thiếu thông báo lỗi " + key)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8080")
    parser.add_argument("--decode", action="store_true", help="Giải mã JPEG và MP4 bằng Pillow và PyAV")
    parser.add_argument("--frontend", help="URL Static Site khi triển khai riêng")
    options = parser.parse_args()
    print(json.dumps(run(options.url.rstrip("/"), options.decode, options.frontend), ensure_ascii=False, indent=2))
