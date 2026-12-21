from io import BytesIO
from pathlib import Path
from time import monotonic, sleep
import subprocess
from types import SimpleNamespace

import imageio_ffmpeg
from PIL import Image


def photo(format="JPEG"):
    stream = BytesIO()
    Image.new("RGB", (80, 60), "#adbfae").save(stream, format=format)
    return stream.getvalue()


def test_image_detection_and_upload(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/signs").json()
    valid = {"file": ("test.jpg", photo(), "image/jpeg")}
    response = client.post("/api/detect/image", files=valid)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["mode"] == "mock" and data["annotated_image"].startswith("data:image/jpeg;base64,")
    assert data["detections"][0]["bbox"] == [20, 15, 60, 45]
    assert data["detections"][0]["class_id"] == 0
    assert not client.post("/api/detect/image?threshold=.99", files=valid).json()["detections"]
    for filename, content, mime, status in (
        ("some.txt", b"text", "text/plain", 415),
        ("broken.jpg", b"not a jpeg", "image/jpeg", 422),
        ("oversized.jpg", b"x" * (2 * 1024**2), "image/jpeg", 413),
    ):
        response = client.post("/api/detect/image", files={"file": (filename, content, mime)})
        assert response.status_code == status and "error" in response.json(), response.text


def test_catalog_code_for_speed_variants(client, monkeypatch):
    from ai import inference
    from backend.services.detection_service import detect_with_model
    from detector import Detection

    sample = [Detection("P.127-40", "40 km/h", .9, (0, 0, 20, 20)),
              Detection("P-102", "Cấm đi ngược chiều", .8, (0, 0, 10, 10))]
    monkeypatch.setattr(inference, "get_detector", lambda _path: SimpleNamespace(detect=lambda *_: sample))
    with Image.new("RGB", (80, 60)) as image:
        assert [item.code for item in detect_with_model(image, .25)] == ["P.127-40", "P.102"]


def test_image_fallback_keeps_score_and_catalog_class(client, monkeypatch):
    import yolo
    from ai import inference
    from backend.core.config import settings
    from detector import Detection

    monkeypatch.setattr(settings, "detection_mode", "model")
    monkeypatch.setattr(settings, "model_path", Path("primary.onnx"))
    monkeypatch.setattr(yolo, "model_ready", lambda: True)
    fallback = [
        Detection("P-102", "P-102", .846, (10, 10, 30, 30)),
        Detection("P-127", "Tốc độ tối đa cho phép", .99, (40, 10, 60, 30)),
    ]
    primary = []
    fallback_scales = []

    def detector_for(path=None):
        def detect(_image, threshold, *, input_scale=1.0):
            if not path:
                fallback_scales.append(input_scale)
            results = primary if path else fallback
            return [item for item in results if item.score >= threshold]

        return SimpleNamespace(detect=detect)

    monkeypatch.setattr(inference, "get_detector", detector_for)
    files = {"file": ("road.jfif", photo(), "image/jpeg")}

    response = client.post("/api/detect/image?threshold=.25", files=files)
    assert response.status_code == 200
    result, = response.json()["detections"]
    assert (result["code"], result["name"], result["score"], result["class_id"]) == (
        "P.102", "Cấm đi ngược chiều", .846, 0,
    )
    assert fallback_scales == [1.0]

    strict = client.post("/api/v1/detect?threshold=.95", files=files)
    assert strict.status_code == 200 and strict.json()["detections"] == []
    assert fallback_scales == [1.0, 1.0, .4]

    primary.append(Detection("P.127-40", "40 km/h", .80, (40, 10, 60, 30)))
    fallback.append(Detection("P-130", "P-130", .72, (40, 10, 61, 31)))
    fallback.append(Detection("W-224", "W-224", .42, (10, 38, 30, 57)))
    response = client.post("/api/detect/image?threshold=.25", files=files)
    assert [item["code"] for item in response.json()["detections"]] == ["P.102", "P.127-40"]
    assert fallback_scales == [1.0, 1.0, .4, 1.0]


def test_still_image_detector_finds_large_sign_alongside_small_sign(monkeypatch):
    from detector import Detection
    from yolo import YoloDetector

    detector = YoloDetector.__new__(YoloDetector)
    small_sign = Detection("P.102", "Cấm đi ngược chiều", .8, (5, 25, 15, 35))
    bus_stop = Detection("I.434a", "Bến xe buýt", .91, (25, 10, 65, 60))
    duplicate = Detection("I.434a", "Bến xe buýt", .75, (23, 11, 66, 59))
    scaled_noise = Detection("P.130", "Nhiễu", .98, (80, 70, 90, 80))
    passes = {
        1.0: [small_sign],
        .5: [duplicate, scaled_noise],
        .3: [bus_stop],
    }
    monkeypatch.setattr(detector, "detect", lambda _image, _threshold, *, input_scale=1.0: passes[input_scale])
    with Image.new("RGB", (100, 100)) as image:
        assert detector.detect_still_image(image, .25) == [bus_stop, small_sign]


def test_profile_password_and_permissions(client, account):
    user, headers, credentials = account
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.post("/api/auth/register", json={**credentials, "name": "Tester", "role": "admin"}).status_code == 422
    assert client.put("/api/users/me", headers=headers, json={"name": "Updated"}).json()["name"] == "Updated"
    changed = client.put("/api/users/password", headers=headers, json={
        "current_password": credentials["password"], "new_password": "new-password-4019",
    })
    assert changed.status_code == 200, changed.text
    assert client.get("/api/users/me", headers=headers).status_code == 401
    assert client.get("/api/users/me", headers={"Authorization": "Bearer " + changed.json()["access_token"]}).json()["id"] == user["id"]


def test_history_ownership(client, account):
    _, headers, _ = account
    from secrets import token_hex

    another = {"email": f"extra-{token_hex(5)}@example.com", "password": "temporary-test-password"}
    assert client.post("/api/auth/register", json={**another, "name": "Other User"}).status_code == 201
    token = client.post("/api/auth/login", json=another).json()["access_token"]
    other = {"Authorization": "Bearer " + token}
    image = client.post("/api/detect/image", headers=headers, files={"file": ("test.jpg", photo(), "image/jpeg")}).json()
    path = f"/api/history/{image['history_id']}"
    assert client.get(path, headers=headers).json()["count"] == 1
    assert client.get(path, headers=other).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.get("/api/statistics", headers=headers).json()["sessions"] == 0
    assert client.delete(path, headers=headers).status_code == 204


def test_camera(client, account):
    _, headers, _ = account
    with client.websocket_connect("/api/detect/camera") as socket:
        socket.send_json({"token": headers["Authorization"].split()[1]})
        assert socket.receive_json()["type"] == "ready"
        socket.send_bytes(photo())
        first = socket.receive_json()
        assert first["type"] == "result" and first["width"] == 80
        socket.send_bytes(photo())
        assert socket.receive_json()["type"] == "result"
        socket.send_text("stop")
        result = socket.receive_json()
    assert client.get(f"/api/history/{result['history_id']}", headers=headers).json()["count"] == 1


def test_video(client, account, tmp_path):
    _, headers, _ = account
    source = tmp_path / "source.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=s=80x60:d=1:r=8", "-c:v", "libx264", str(source)], check=True)
    with source.open("rb") as file:
        response = client.post("/api/detect/video", headers=headers, files={"file": ("source.mp4", file, "video/mp4")})
    assert response.status_code == 202, response.text
    path = f"/api/detect/video/{response.json()['id']}"
    assert client.get(path).status_code == 401
    deadline = monotonic() + 30
    while monotonic() < deadline:
        job = client.get(path, headers=headers).json()
        if job["status"] in {"done", "failed"}:
            break
        sleep(.1)
    assert job["status"] == "done" and job["progress"] == 100, job
    output = client.get(path + "/download", headers=headers)
    assert output.status_code == 200 and b"ftyp" in output.content[:32]
    assert client.get(f"/api/history/{job['history_id']}", headers=headers).json()["source"] == "video"


def test_admin_changes_and_token_revocation(client, account):
    user, old_headers, credentials = account
    login = client.post("/api/auth/login", json={"email": "test-suite-admin@example.com", "password": "test-fixture-only-2917"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    status = f"/api/admin/users/{user['id']}/status"
    assert client.patch(status, headers=headers, json={"active": False}).json()["active"] is False
    assert client.get("/api/users/me", headers=old_headers).status_code == 401
    assert client.patch(status, headers=headers, json={"active": True}).json()["active"]
    assert client.get("/api/users/me", headers=old_headers).status_code == 401
    assert client.post("/api/auth/login", json=credentials).status_code == 200
    slug = credentials["email"].split("@")[0]
    category = client.post("/api/admin/categories", headers=headers, json={"slug": slug, "name": "Nhóm thử nghiệm"})
    assert category.status_code == 201, category.text
    sign = client.post("/api/admin/signs", headers=headers, json={
        "code": "T.1", "yolo_name": f"T.1-{slug}", "name": "Biển thử", "meaning": "Kiểm thử",
        "category_id": category.json()["id"],
    })
    assert sign.status_code == 201 and sign.json()["class_id"] is None
    sign_id = sign.json()["id"]
    assert client.get(f"/api/signs/{sign_id}").status_code == 200
    assert client.patch(f"/api/admin/signs/{sign_id}/status", headers=headers, json={"active": False}).status_code == 200
    assert client.get(f"/api/signs/{sign_id}").status_code == 404
