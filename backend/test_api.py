"""Kiểm tra API với YOLO thật và tệp mẫu trong kho."""
import base64
import json
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from main import app, ORIGIN, MAX_FILE_BYTES, MAX_IMAGE_EDGE, LABELS_VI

SAMPLES = Path(__file__).resolve().parents[1] / "frontend" / "public"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    for url in ["/health", "/api/health"]:
        response = client.get(url)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
    assert client.get("/docs").status_code == 200


def test_image(client):
    model = id(app.state.model)
    data = (SAMPLES / "bus.jpg").read_bytes()
    response = client.post("/api/detect/image", files={"file": ("bus.jpeg", data, "image/jpeg")},
                           headers={"X-Confidence": "0.50"})
    assert response.status_code == 200
    result = response.json()
    assert result["count"] == len(result["detections"]) == sum(result["counts"].values()) > 0
    assert result["counts"]["bus"] >= 1
    assert result["threshold"] == 0.5 and result["inference_ms"] > 0
    assert all(d["confidence"] >= 0.5 and len(d["box"]) == 4 for d in result["detections"])
    assert set(LABELS_VI) == set(app.state.model.names.values())
    assert result["labels_vi"]["bus"] == "Xe buýt"
    assert result["labels_vi"]["person"] == "Người"
    assert all(d["label_vi"] == LABELS_VI[d["label"]] for d in result["detections"])
    assert base64.b64decode(result["annotated_image"].split(",")[1]).startswith(b"\xff\xd8")
    assert id(app.state.model) == model


def test_phone_jpeg_with_auxiliary_image(client):
    # JPEG có ảnh phụ và cờ EXIF yêu cầu xoay 90 độ sang phải.
    with Image.open(SAMPLES / "bus.jpg") as sample:
        main = sample.resize((3024, 4032)).transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    buf = BytesIO()
    main.save(buf, format="MPO", save_all=True, exif=exif,
              append_images=[Image.new("RGB", (256, 192))])
    with Image.open(buf) as jpeg:
        assert jpeg.format == "MPO" and jpeg.n_frames == 2
    response = client.post("/api/detect/image", files={"file": ("phone.jpeg", buf.getvalue(), "image/jpeg")})
    assert response.status_code == 200
    result = response.json()
    assert result["counts"]["bus"] >= 1
    encoded = result["annotated_image"].split(",", 1)[1]
    with Image.open(BytesIO(base64.b64decode(encoded))) as output:
        assert output.size == (MAX_IMAGE_EDGE * 3 // 4, MAX_IMAGE_EDGE)


@pytest.mark.parametrize("fmt", ["PNG", "WEBP"])
def test_animated_image(client, fmt):
    buf = BytesIO()
    Image.new("RGB", (16, 16), "white").save(
        buf, format=fmt, save_all=True, duration=100,
        append_images=[Image.new("RGB", (16, 16), "black")])
    response = client.post("/api/detect/image", files={"file": (f"motion.{fmt.lower()}", buf.getvalue())})
    assert response.status_code == 415
    assert "Ảnh động" in response.json()["detail"]


@pytest.mark.parametrize("size,code", [(0, 422), (8, 415), (MAX_FILE_BYTES + 1, 413)])
def test_bad_image(client, size, code):
    response = client.post("/api/detect/image", files={"file": ("test.jpg", b"x" * size, "image/jpeg")})
    assert response.status_code == code
    assert response.json()["detail"]
    assert client.get("/health").status_code == 200


def test_threshold(client):
    response = client.post("/api/detect/image", files={"file": ("sample.jpg", b"x")},
                           headers={"X-Confidence": "1.2"})
    assert response.status_code == 422


def test_preflight(client):
    for origin, expected in [(ORIGIN, 200), ("https://example.org", 400)]:
        response = client.options("/api/detect/image", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Confidence"})
        assert response.status_code == expected
        assert response.headers.get("access-control-allow-origin") == (ORIGIN if expected == 200 else None)


def test_video(client):
    data = (SAMPLES / "bus-demo.mp4").read_bytes()
    response = client.post("/api/detect/video", files={"file": ("sample.mp4", data, "video/mp4")})
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"
    assert response.content[4:8] == b"ftyp"
    summary = json.loads(response.headers["x-video-summary"])
    assert summary["frames"] == 60 and summary["inference_ms"] > 0
    assert summary["counts"]["bus"] >= summary["peaks"]["bus"] >= 1
    assert summary["labels_vi"]["bus"] == "Xe buýt"
    assert set(summary["labels_vi"]) == set(summary["counts"])
