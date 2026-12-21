"""Report photo and traffic-sign counts for each class and YOLO split."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

if __package__:
    from . import dataset_common as data
else:
    import dataset_common as data


def statistics(root: Path, classes: list[dict]) -> dict:
    data.check_config(root, classes)
    splits = {}
    class_rows = [{key: item[key] for key in ("class_id", "code", "yolo_name", "name_vi")}
                  for item in classes]
    for split in data.SPLITS:
        images = data.index_files(root / "images" / split, set(data.IMAGE_FORMATS))
        labels = data.index_files(root / "labels" / split, {".txt"})
        if not images or images.keys() != labels.keys():
            raise ValueError(f"{split}: tập rỗng hoặc có ảnh và nhãn không khớp. Hãy chạy validate_dataset.py.")
        by_image = Counter()
        by_box = Counter()
        for label in labels.values():
            try:
                ids = [box.class_id for box in data.read_labels(label, len(classes))]
            except ValueError as error:
                raise ValueError(f"{label}: {error}") from error
            by_image.update(set(ids))
            by_box.update(ids)
        splits[split] = {"images": len(images), "boxes": by_box.total()}
        for class_id, row in enumerate(class_rows):
            row[split] = {"images": by_image[class_id], "boxes": by_box[class_id]}

    total = {key: sum(split[key] for split in splits.values()) for key in ("images", "boxes")}
    for split in splits.values():
        split["image_percentage"] = round(100 * split["images"] / total["images"], 2)
    for row in class_rows:
        row["total"] = {key: sum(row[split][key] for split in data.SPLITS) for key in ("images", "boxes")}
    return {"total": total, "splits": splits, "classes": class_rows}


def write_csv(path: Path, class_rows: list[dict]) -> None:
    groups = (*data.SPLITS, "total")
    metadata = ("class_id", "code", "yolo_name", "name_vi")
    metrics = ("images", "boxes")
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*metadata, *(f"{split}_{key}" for split in groups for key in metrics)])
        for row in class_rows:
            writer.writerow([*(row[key] for key in metadata), *(row[split][key] for split in groups for key in metrics)])


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=data.DATASET_DIR)
    parser.add_argument("--classes", type=Path, default=data.CLASSES_FILE)
    args = parser.parse_args()

    try:
        result = statistics(args.dataset, data.load_classes(args.classes))
        data.dump_json(args.dataset / "statistics.json", result)
        write_csv(args.dataset / "class_statistics.csv", result["classes"])
    except (OSError, ValueError) as error:
        parser.exit(1, f"Lỗi thống kê: {error}\n")

    for split, row in result["splits"].items():
        print(f"{split}: {row['images']} ảnh ({row['image_percentage']:.2f}%), {row['boxes']} biển.")
    print(f"Tổng: {result['total']['images']} ảnh, {result['total']['boxes']} biển, {len(result['classes'])} lớp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
