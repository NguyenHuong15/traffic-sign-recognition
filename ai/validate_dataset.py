"""Verify image/label pairing, YOLO coordinates and split isolation."""

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image

if __package__:
    from . import dataset_common as data
else:
    import dataset_common as data


def check_manifest(root: Path, splits: dict[str, str], errors: list[dict]) -> None:
    manifest = root / "split_manifest.csv"
    if not manifest.is_file():
        return
    seen = set()
    group_splits = {}
    with manifest.open(encoding="utf-8", newline="") as file:
        rows = csv.DictReader(file)
        if rows.fieldnames != ["image", "split", "group_id"]:
            errors.append({"file": manifest.name, "detail": "Cột của danh sách ảnh không hợp lệ."})
            return
        for row in rows:
            name, split, group = row["image"], row["split"], row["group_id"]
            if name in seen or splits.get(name) != split or not group or not group.isdecimal():
                errors.append({"file": manifest.name, "detail": f"Dòng không khớp dữ liệu: {row}"})
                continue
            seen.add(name)
            if group_splits.setdefault(group, split) != split:
                errors.append({"file": manifest.name, "detail": f"Nhóm {group} xuất hiện ở nhiều tập."})
    for name in sorted(splits.keys() - seen):
        errors.append({"file": manifest.name, "detail": f"Thiếu ảnh {name}."})


def validate(root: Path, classes: list[dict]) -> dict:
    errors = []
    summary = {}
    fingerprints = defaultdict(list)
    digests = {}
    splits = {}
    data.check_config(root, classes)
    for split in data.SPLITS:
        images = data.index_files(root / "images" / split, set(data.IMAGE_FORMATS))
        labels = data.index_files(root / "labels" / split, {".txt"})
        class_ids = set()
        box_count = 0
        if not images:
            errors.append({"file": f"images/{split}", "detail": "Tập ảnh rỗng."})
        for key in sorted(labels.keys() - images.keys()):
            errors.append({"file": labels[key].relative_to(root).as_posix(), "detail": "Thiếu ảnh tương ứng."})
        for key, image in images.items():
            relative = image.relative_to(root).as_posix()
            if splits.setdefault(image.name, split) != split:
                errors.append({"file": relative, "detail": "Tên ảnh xuất hiện ở nhiều tập."})
            try:
                signature = data.fingerprint(image)
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
                errors.append({"file": relative, "detail": f"Ảnh lỗi: {error}"})
            else:
                other = digests.setdefault(signature.digest, relative)
                if other != relative:
                    errors.append({"file": relative, "detail": f"Trùng nội dung ảnh {other}."})
                fingerprints[split].append((relative, signature))
            if key not in labels:
                errors.append({"file": relative, "detail": "Thiếu tệp nhãn tương ứng."})
                continue
            label = labels[key]
            try:
                boxes = data.read_labels(label, len(classes))
            except (OSError, ValueError) as error:
                errors.append({"file": label.relative_to(root).as_posix(), "detail": str(error)})
                continue
            box_count += len(boxes)
            class_ids.update(box.class_id for box in boxes)
        summary[split] = {"images": len(images), "labels": len(labels), "boxes": box_count,
                          "missing_classes": sorted(set(range(len(classes))) - class_ids)}

    for index, split in enumerate(data.SPLITS):
        for other_split in data.SPLITS[:index]:
            for name, signature in fingerprints[split]:
                for other_name, other in fingerprints[other_split]:
                    if signature.digest != other.digest and data.similar_frames(signature, other):
                        errors.append({"file": name, "detail": f"Ảnh gần giống {other_name} ở tập khác."})
    check_manifest(root, splits, errors)
    return {"valid": not errors, "splits": summary, "error_count": len(errors), "errors": errors}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=data.DATASET_DIR)
    parser.add_argument("--classes", type=Path, default=data.CLASSES_FILE)
    parser.add_argument("--report", type=Path, help="Tệp JSON nhận kết quả kiểm tra.")
    args = parser.parse_args()

    root = args.dataset.resolve()
    try:
        report = validate(root, data.load_classes(args.classes))
    except (OSError, ValueError) as error:
        report = {"valid": False, "splits": {}, "error_count": 1,
                  "errors": [{"file": str(root), "detail": str(error)}]}
    try:
        if args.report:
            data.dump_json(args.report, report)
    except OSError as error:
        parser.exit(1, f"Lỗi ghi báo cáo: {error}\n")

    for split, summary in report["splits"].items():
        print(f"{split}: {summary['images']} ảnh, {summary['labels']} tệp nhãn, {summary['boxes']} biển.")
        if summary["missing_classes"]:
            print(f"Lớp vắng trong {split}: {summary['missing_classes']}")
    for error in report["errors"][:20]:
        print(f"{error['file']}: {error['detail']}", file=sys.stderr)
    print(f"Tổng lỗi: {report['error_count']}")
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
