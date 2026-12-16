from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from yolo import LABELS, MODEL_DIR, WEIGHTS


BASE = "https://huggingface.co/liamxdev/vtsr/resolve/550d5844685059befd78909414baa33202700c87/"
WEIGHTS_SHA256 = "08586b55e8761ba257035a4c1fcd12aeec5ae5206eb737f4fe16029e64c01854"


def download(target, expected_sha=None):
    if expected_sha and target.is_file() and sha256(target.read_bytes()).hexdigest() == expected_sha:
        return
    print(f"Đang tải {target.name}…", flush=True)
    with urlopen(BASE + target.name, timeout=25) as response:
        content = response.read(8_000_001)
    if len(content) > 8_000_000 or (expected_sha and sha256(content).hexdigest() != expected_sha):
        raise ValueError(f"Tệp {target.name} bị lỗi hoặc không khớp bản phát hành.")
    temporary = NamedTemporaryFile(dir=MODEL_DIR, delete=False)
    temp_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(content)
        temp_path.replace(target)
    finally:
        temp_path.unlink(missing_ok=True)


def main():
    MODEL_DIR.mkdir(exist_ok=True)
    try:
        download(WEIGHTS, WEIGHTS_SHA256)
        download(LABELS)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Không tải được mô hình từ Hugging Face. {error}") from None
    print(f"Đã lưu mô hình vào {MODEL_DIR}")


if __name__ == "__main__":
    main()
