from io import BytesIO
import json
from pathlib import Path
from time import monotonic, sleep
import subprocess
from types import SimpleNamespace

import imageio_ffmpeg
from PIL import Image, ImageDraw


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
    from app import Detection

    sample = [Detection("P.127-40", "40 km/h", .9, (0, 0, 20, 20)),
              Detection("P-102", "Cấm đi ngược chiều", .8, (0, 0, 10, 10))]
    monkeypatch.setattr(inference, "get_detector", lambda _path: SimpleNamespace(detect=lambda *_: sample))
    with Image.new("RGB", (80, 60)) as image:
        assert [item.code for item in detect_with_model(image, .25)] == ["P.127-40", "P.102"]


def test_image_fallback_keeps_score_and_catalog_class(client, monkeypatch):
    import app as runtime
    from ai import inference
    from backend.core.config import settings
    from app import Detection

    monkeypatch.setattr(settings, "detection_mode", "model")
    monkeypatch.setattr(settings, "model_path", Path("primary.onnx"))
    monkeypatch.setattr(runtime, "model_ready", lambda: True)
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
    from app import Detection, YoloDetector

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


def test_image_detection_verifies_stop_and_blank_warning_faces(client, monkeypatch):
    from PIL import ImageDraw
    from ai import image_signs, inference
    from backend.core.config import settings
    from app import Detection

    monkeypatch.setattr(settings, "detection_mode", "model")
    monkeypatch.setattr(settings, "model_path", None)
    stop_box = (0, 0, 64, 64)
    blank_box = (64, 0, 128, 64)
    warning_box = (128, 0, 192, 64)
    primary = [Detection("P.123b", "Cấm rẽ phải", .92, stop_box),
               Detection("W.207", "Giao nhau", .90, blank_box),
               Detection("W.207", "Giao nhau", .85, warning_box)]
    stop_candidates = [Detection("stop sign", "stop sign", .88, stop_box),
                       Detection("stop sign", "stop sign", .79, blank_box)]
    monkeypatch.setattr(inference, "get_detector", lambda _: SimpleNamespace(detect=lambda *_: primary))
    monkeypatch.setattr(image_signs, "STOP_WEIGHTS", Path(__file__))
    monkeypatch.setattr(image_signs, "get_stop_detector",
                        lambda: SimpleNamespace(detect=lambda *_: stop_candidates))

    with Image.new("RGB", (192, 64), "#efa620") as image:
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 63, 63), fill="#cc1d24")
        for x in (13, 23, 33, 43):
            draw.rectangle((x, 21, x + 3, 42), fill="white")
        draw.rectangle((156, 22, 163, 48), fill="black")
        output = BytesIO()
        image.save(output, format="PNG")

    response = client.post("/api/detect/image", files={"file": ("signs.png", output.getvalue(), "image/png")})
    assert response.status_code == 200, response.text
    stop, warning = response.json()["detections"]
    assert (stop["code"], stop["category"], stop["score"]) == ("R.122", "Biển hiệu lệnh", .88)
    assert (warning["code"], warning["box"]) == ("W.207", list(warning_box))


def test_image_expansion_keeps_existing_signs_and_filters_new_classes(client, monkeypatch):
    from ai import inference
    from backend.core.config import settings
    from backend.services import detection_service
    from app import Detection

    monkeypatch.setattr(settings, "model_path", None)
    monkeypatch.setattr(detection_service, "detect_stop_signs", lambda *_: [])
    monkeypatch.setattr(inference, "EXPANSION_WEIGHTS", Path(__file__))
    monkeypatch.setattr(inference, "expansion_catalog", lambda: {
        "P.103a": {"name_vi": "Cấm xe ô tô", "min_score": .55},
        "R.303": {"name_vi": "Nơi giao nhau chạy theo vòng xuyến", "min_score": .7},
    })
    sample = Detection("P.102", "Cấm đi ngược chiều", .8, (2, 2, 16, 16))
    weak = Detection("W.245a", "Đi chậm", .4, (18, 2, 36, 18))
    candidates = [Detection("P.103a", "", .9, sample.box),
                  Detection("R.303", "", .85, weak.box),
                  Detection("P.103a", "", .8, (20, 20, 38, 38)),
                  Detection("P.104", "", .9, (50, 20, 62, 38)),
                  Detection("R.303", "", .6, (45, 40, 60, 55))]
    monkeypatch.setattr(inference, "get_detector", lambda _: SimpleNamespace(detect=lambda *_: [sample, weak]))
    monkeypatch.setattr(inference, "get_expansion_detector", lambda: SimpleNamespace(detect=lambda *_: candidates))
    with Image.new("RGB", (80, 60), "white") as image:
        detections = detection_service.detect_with_model(image, .25, still_image=True)
        assert [(item.code, item.name) for item in detections] == [
            ("R.303", "Nơi giao nhau chạy theo vòng xuyến"),
            ("P.102", "Cấm đi ngược chiều"), ("P.103a", "Cấm xe ô tô"),
        ]
        assert [item.code for item in detection_service.detect_with_model(image, .25)] == ["P.102", "W.245a"]


def test_photo_symbols_correct_speed_and_prohibition_labels():
    from ai.photo_signs import CATALOG_ART, REFERENCE_DIR, verify_face

    fixtures = [
        (CATALOG_ART / "P.127-50.webp", "P.127-40", "P.127-50"),
        (CATALOG_ART / "P.127-60.webp", "P.127-40", "P.127-60"),
        (CATALOG_ART / "P.107.webp", "P.107", "P.107"),
        (REFERENCE_DIR / "P.112.png", "P.123a", "P.112"),
        (REFERENCE_DIR / "P.115.png", "P.127-60", "P.115"),
        (REFERENCE_DIR / "P.117.png", "P.127-60", "P.117"),
        (REFERENCE_DIR / "P.128.png", "P.107", "P.128"),
        (REFERENCE_DIR / "W.240.png", "W.207", "W.240"),
    ]
    fixtures.extend((path, "P.123b", path.stem) for path in REFERENCE_DIR.glob("P.124*.png"))
    fixtures.extend((path, "I.407a", path.stem) for path in REFERENCE_DIR.glob("R.412*.png"))
    for path, proposal, expected in fixtures:
        with Image.open(path) as source, source.convert("RGB") as image:
            result = verify_face(image, (0, 0, *image.size), proposal)
        assert result is not None and result[0] == expected and result[1] <= 1.

    with Image.open(CATALOG_ART / "I.407a.webp") as source, source.convert("RGB") as image:
        assert verify_face(image, (0, 0, *image.size), "I.407a") is None
    with Image.open(REFERENCE_DIR / "P.116.png") as source, source.convert("RGB") as image:
        result = verify_face(image, (0, 0, *image.size), "P.127-60")
        assert result is None or result[0] != "P.115"


def test_combined_vehicle_sign_replaces_a_false_turn_detection(monkeypatch):
    import numpy as np
    from PIL import ImageDraw

    from ai.photo_signs import REFERENCE_DIR
    from backend.schemas.detection import Detection
    from backend.services import detection_service

    with Image.new("RGB", (128, 128), "white") as image:
        draw = ImageDraw.Draw(image)
        draw.ellipse((0, 0, 127, 127), outline="#cf1632", width=16)
        draw.line((16, 16, 112, 112), fill="#cf1632", width=14)
        for code, (x, y) in [("P.111b", (23, 70)), ("P.111d", (63, 36))]:
            with Image.open(REFERENCE_DIR / f"{code}.png") as icon:
                black = np.asarray(icon.convert("RGB")).max(axis=2) < 108
            mask = Image.fromarray(black.astype(np.uint8) * 255)
            mask = mask.crop(mask.getbbox())
            mask.thumbnail((41, 26))
            image.paste("black", (x, y, x + mask.width, y + mask.height), mask)

        box = (0, 0, *image.size)
        false_turn = Detection(code="P.123b", name="Cấm rẽ phải", score=.71, box=box)
        proposal = Detection(code="P.111", name="", score=.87, box=box)
        monkeypatch.setattr(detection_service, "notebook_proposals", lambda _: [proposal])
        verified = detection_service.verify_photo_results(image, [false_turn], .25)

    assert [(item.code, item.score, item.box) for item in verified] == [("P.111", .87, box)]

    from ai.photo_signs import CATALOG_ART, verify_face

    with Image.open(CATALOG_ART / "P.107.webp") as source, source.convert("RGB") as face:
        result = verify_face(face, (0, 0, *face.size), "P.111")
        assert result is not None and result[0] == "P.107"


def test_arrow_on_a_lane_board_is_not_a_separate_one_way_sign(monkeypatch):
    from ai.photo_signs import REFERENCE_DIR
    from backend.schemas.detection import Detection
    from backend.services import detection_service

    monkeypatch.setattr(detection_service, "notebook_proposals", lambda _: [])
    arrow = Detection(code="I.407a", name="Đường một chiều", score=.36, box=(20, 8, 113, 83))
    with Image.open(REFERENCE_DIR / "R.412f.png") as source, source.convert("RGB") as image:
        verified = detection_service.verify_photo_results(image, [arrow], .25)
    assert [item.code for item in verified] == ["R.412f"]


def test_photo_speed_reading_straightens_an_oblique_sign():
    import cv2
    import numpy as np

    from ai.photo_signs import CATALOG_ART, SPEEDS, verify_face
    from app import color_masks

    corners = np.float32([(0, 0), (119, 0), (119, 119), (0, 119)])
    skewed = np.float32([(22, 57), (144, 19), (142, 117), (20, 145)])
    transform = cv2.getPerspectiveTransform(corners, skewed)
    for speed in SPEEDS:
        code = f"P.127-{speed}"
        with Image.open(CATALOG_ART / f"{code}.webp") as source:
            pixels = np.asarray(source.convert("RGB").resize((120, 120), Image.Resampling.LANCZOS))
        warped = cv2.warpPerspective(pixels, transform, (160, 160), borderValue=(75, 112, 161))
        red, _ = color_masks(warped)
        ys, xs = np.nonzero(red)
        with Image.fromarray(warped[ys.min():ys.max()+1, xs.min():xs.max()+1]) as photo:
            result = verify_face(photo, (0, 0, *photo.size), "P.127-40")
            assert result is not None and result[0] == code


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
    from secrets import token_hex
    from backend.database import SessionLocal
    from backend.schemas.detection import Detection
    from backend.services.history_service import save_session

    user, headers, _ = account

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
    with SessionLocal() as db:
        for name in ("Nhóm biển cấm xe ba bánh", "Biển ghép cấm xe ba bánh"):
            sign = Detection(code="P.111", name=name, score=.87, box=(5, 5, 35, 35))
            save_session(db, user["id"], "image", "sample.jpg", "model", [sign])
    metrics = client.get("/api/statistics", headers=headers).json()
    assert metrics["sessions"] == 2
    assert [(item["code"], item["count"]) for item in metrics["top"]] == [("P.111", 2)]
    assert client.get("/api/statistics", headers=other).json()["sessions"] == 0
    assert client.get("/api/admin/statistics", headers=headers).status_code == 403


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


def test_camera_recovers_keep_right_in_a_bright_phone_frame(client, account, monkeypatch):
    from backend.core.config import settings
    from backend.schemas.detection import Detection
    from backend.services import detection_service

    monkeypatch.setattr(settings, "detection_mode", "model")
    primary = Detection(code="P.102", name="Cấm đi ngược chiều", score=.33, box=(110, 8, 171, 68))
    monkeypatch.setattr(detection_service, "detect_with_model", lambda *_args, **_kwargs: [primary.model_copy()])

    def frame(mirrored):
        face = Image.new("RGB", (66, 66), "#f8f8f8")
        draw = ImageDraw.Draw(face)
        draw.ellipse((0, 0, 65, 65), fill="#10e4f0")
        draw.polygon(((55, 45), (35, 46), (39, 40), (12, 29), (15, 21),
                      (42, 32), (45, 26)), fill="white")
        if mirrored:
            face = face.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        canvas = Image.new("RGB", (200, 160), "#f8f8f8")
        canvas.paste(face, (110, 74))
        stream = BytesIO()
        canvas.save(stream, format="JPEG", quality=80)
        return stream.getvalue()

    _, headers, _ = account
    with client.websocket_connect("/api/detect/camera") as socket:
        socket.send_json({"token": headers["Authorization"].split()[1], "threshold": .25})
        assert socket.receive_json()["mode"] == "model"
        socket.send_bytes(frame(mirrored=False))
        result = {item["code"]: item for item in socket.receive_json()["detections"]}
        assert result.keys() == {"P.102", "R.302a"}
        left, top, right, bottom = result["R.302a"]["bbox"]
        assert 106 <= left <= 114 and 70 <= top <= 78 and 172 <= right <= 181 and 136 <= bottom <= 145
        socket.send_bytes(frame(mirrored=True))
        assert [item["code"] for item in socket.receive_json()["detections"]] == ["P.102"]
        socket.send_text("stop")
        done = socket.receive_json()
    history = client.get(f"/api/history/{done['history_id']}", headers=headers).json()
    assert {item["code"] for item in history["detections"]} == {"P.102", "R.302a"}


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


def test_catalog_sign_image_upload_and_replacement(client, account):
    _, member_headers, credentials = account
    login = client.post("/api/auth/login", json={"email": "test-suite-admin@example.com", "password": "test-fixture-only-2917"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    category = client.get("/api/categories").json()[0]
    code = "T." + credentials["email"].split("@")[0]
    form = {"code": code, "yolo_name": code, "name": "Biển có ảnh", "meaning": "Kiểm thử ảnh", "category_id": category["id"]}
    data = {"sign": json.dumps(form)}
    path = "/api/admin/signs/with-image"
    invalid = client.post(path, headers=headers, data=data, files={"file": ("broken.png", b"invalid", "image/png")})
    assert invalid.status_code == 422
    assert client.get("/api/signs", params={"q": code}).json() == []

    files = {"file": ("sign.png", photo("PNG"), "image/png")}
    assert client.post(path, headers=member_headers, data=data, files=files).status_code == 403
    created = client.post(path, headers=headers, data=data, files=files)
    assert created.status_code == 201, created.text
    sign = created.json()
    image_path = sign["image_url"]
    assert client.get("/api/signs", params={"q": code}).json()[0]["image_url"] == image_path
    first = client.get(image_path)
    assert first.status_code == 200 and first.headers["content-type"] == "image/webp"
    with Image.open(BytesIO(first.content)) as artwork:
        assert artwork.size == (80, 60)

    with BytesIO() as output, Image.new("RGB", (640, 320), "red") as artwork:
        artwork.save(output, format="PNG")
        replacement = {"file": ("replacement.png", output.getvalue(), "image/png")}
    updated = client.put(f"/api/admin/signs/{sign['id']}/image", headers=headers, files=replacement)
    assert updated.status_code == 200 and updated.json()["image_url"] == image_path
    with Image.open(BytesIO(client.get(image_path).content)) as artwork:
        assert artwork.size == (384, 192)
    assert client.patch(f"/api/admin/signs/{sign['id']}/status", headers=headers, json={"active": False}).status_code == 200
    assert client.get(image_path).status_code == 404
