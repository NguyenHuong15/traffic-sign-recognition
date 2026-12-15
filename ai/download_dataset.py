"""Download the public VNTS v8 export and extract its original annotations."""

import argparse
import hashlib
import shutil
import stat
import sys
import tempfile
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


RAW_DIR = Path(__file__).resolve().parent / "raw"
ARCHIVE_NAME = "vietnamese-traffic-signs-v8.zip"
ARCHIVE_SHA256 = "052bc980a7206f8ddd1ec2e59098dbd60a42036d3c7f7384ace4fe6416cbaa76"
DOWNLOAD_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/maitam/vietnamese-traffic-signs"
    "?datasetVersionNumber=8"
)


def download_archive(destination: Path) -> None:
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        partial = Path(stage) / destination.name
        digest = hashlib.sha256()
        with urlopen(DOWNLOAD_URL, timeout=60) as response, partial.open("wb") as file:
            size = response.headers.get("Content-Length")
            signature = response.read(4)
            if signature != b"PK\x03\x04":
                raise ValueError("Kaggle không trả về tệp ZIP. Có thể dùng --archive để nhập tệp tải thủ công.")
            file.write(signature)
            digest.update(signature)
            downloaded = 4
            next_update = 100 * 1024**2
            while chunk := response.read(1024**2):
                file.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                if downloaded >= next_update:
                    print(f"Đã tải {downloaded / 1024**2:.0f} MiB", flush=True)
                    next_update += 100 * 1024**2
        if size and downloaded != int(size):
            raise ValueError(f"ZIP tải chưa đủ ({downloaded}/{size} byte).")
        if digest.hexdigest() != ARCHIVE_SHA256:
            raise ValueError("SHA-256 của tệp tải về không khớp bản VNTS v8 đã công bố trong dự án.")
        with ZipFile(partial) as archive:
            check_archive_layout(archive)
        partial.replace(destination)


def check_archive_layout(archive: ZipFile) -> None:
    names = set(archive.namelist())
    if "archive/classes.txt" not in names or not all(
        any(name.startswith(f"archive/{directory}/") for name in names) for directory in ("images", "labels")
    ):
        raise ValueError("Tệp ZIP không có cấu trúc của VNTS v8.")


def extract_archive(path: Path, destination: Path) -> None:
    with ZipFile(path) as archive, tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        check_archive_layout(archive)
        stage = Path(temp) / "extracted"
        stage.mkdir()
        for member in archive.infolist():
            relative = PurePosixPath(member.filename)
            path_parts = relative.parts
            invalid_parts = any(
                part == ".." or part.endswith((" ", ".")) or any(char in part for char in '\\:<>"|?*')
                for part in path_parts
            )
            if relative.is_absolute() or not path_parts or invalid_parts or stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError(f"Đường dẫn không hợp lệ trong ZIP: {member.filename}")
            target = stage.joinpath(*relative.parts)
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
        stage.rename(destination)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR, help="Thư mục lưu ZIP và dữ liệu gốc.")
    parser.add_argument("--archive", type=Path, help="Dùng ZIP VNTS v8 đã tải thủ công.")
    args = parser.parse_args()

    try:
        raw_dir = args.raw_dir.resolve()
        raw_dir.mkdir(parents=True, exist_ok=True)
        archive = args.archive or raw_dir / ARCHIVE_NAME
        extracted = raw_dir / "vnts-v8"
        if args.archive is None and not archive.is_file():
            download_archive(archive)
        with archive.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        if digest != ARCHIVE_SHA256:
            raise ValueError(f"SHA-256 không khớp VNTS v8. Kiểm tra hoặc tải lại tệp {archive}.")
        if not extracted.exists():
            extract_archive(archive, extracted)
        root = extracted / "archive"
        if not (root / "classes.txt").is_file() or not (root / "images").is_dir() or not (root / "labels").is_dir():
            raise ValueError(f"Thiếu cấu trúc dữ liệu gốc trong {root}.")
    except (OSError, ValueError, BadZipFile, HTTPException) as error:
        parser.exit(1, f"Lỗi tải/giải nén: {error}\n")

    print(f"Dữ liệu gốc: {root}")
    print(f"SHA-256 ZIP: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
