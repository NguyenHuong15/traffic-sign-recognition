"""Training-only transforms. Validation and test use the original frames."""

import argparse
from collections import defaultdict
from pathlib import Path
from random import Random

import yaml
from PIL import Image

from .dataset_common import (
    Box, CLASSES_FILE, DATASET_DIR, IMAGE_FORMATS, index_files, load_classes, read_labels, yolo_config,
)

AUGMENTATION = {
    "baseline": {"mosaic": .35},
    "tuned": {"mosaic": .20, "hsv_v": .32},
}


def training_augmentation(profile):
    return {"fliplr": 0., "flipud": 0., "close_mosaic": 0, **AUGMENTATION[profile]}


def crop_around(image: Image.Image, target: Box, margin: float):
    width, height = image.size
    side = max(target.width * width, target.height * height) * margin
    crop_width = min(width, round(side))
    crop_height = min(height, round(side))
    x = max(0, min(width - crop_width, round(target.x * width - crop_width / 2)))
    y = max(0, min(height - crop_height, round(target.y * height - crop_height / 2)))
    return (x, y, x + crop_width, y + crop_height)


def crop_labels(boxes: list[Box], size: tuple[int, int], crop: tuple[int, int, int, int]):
    width, height = size
    x, y, right_edge, bottom_edge = crop
    new_width = right_edge - x
    new_height = bottom_edge - y
    for box in boxes:
        left, top, right, bottom = box.corners
        x1, y1 = max(left * width, x), max(top * height, y)
        x2, y2 = min(right * width, right_edge), min(bottom * height, bottom_edge)
        if x2 <= x1 or y2 <= y1:
            continue
        if (x2 - x1) * (y2 - y1) < .30 * box.width * width * box.height * height:
            continue
        yield Box(box.class_id, ((x1 + x2) / 2 - x) / new_width, ((y1 + y2) / 2 - y) / new_height,
                  (x2 - x1) / new_width, (y2 - y1) / new_height)


def create_closeups(dataset: Path, output: Path, per_class: int, seed: int, *,
                    classes_path: Path = CLASSES_FILE):
    classes = load_classes(classes_path)
    images = index_files(dataset / "images/train", set(IMAGE_FORMATS))
    labels = index_files(dataset / "labels/train", {".txt"})
    if images.keys() != labels.keys():
        raise ValueError("Ảnh và nhãn trong tập Train không khớp.")

    if per_class <= 0:
        raise ValueError("Số lượng ảnh cận cảnh mỗi lớp phải lớn hơn 0.")
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"Thư mục {output} đã có dữ liệu. Chọn một thư mục đầu ra trống.")
    output_images = output / "images/train"
    output_labels = output / "labels/train"
    output_images.mkdir(parents=True, exist_ok=True)
    output_labels.mkdir(parents=True, exist_ok=True)

    rng = Random(seed)
    candidates = defaultdict(list)
    for stem, path in images.items():
        boxes = read_labels(labels[stem], len(classes))
        with Image.open(path) as image:
            width, height = image.size
        largest = {}
        for box in boxes:
            if min(box.width * width, box.height * height) < 14:
                continue
            current = largest.get(box.class_id)
            if current is None or box.width * box.height > current.width * current.height:
                largest[box.class_id] = box
        for class_id, box in largest.items():
            candidates[class_id].append((path, boxes, box))

    closeups = []
    for class_id, pool in sorted(candidates.items()):
        for path, boxes, target in rng.sample(pool, min(per_class, len(pool))):
            with Image.open(path) as image:
                crop = crop_around(image, target, rng.uniform(2.0, 3.7))
                stem = f"{path.stem}-closeup-{class_id}"
                crop_path = output_images / f"{stem}.jpg"
                image.crop(crop).convert("RGB").save(crop_path, quality=93)
                rows = crop_labels(boxes, image.size, crop)
                (output_labels / f"{stem}.txt").write_text(
                    "".join(f"{box.yolo_row()}\n" for box in rows), encoding="utf-8",
                )
            closeups.append(crop_path)

    train = output / "train.txt"
    train.write_text("".join(f"{path}\n" for path in [*images.values(), *closeups]), encoding="utf-8")
    config = yolo_config(classes)
    config.update(train=str(train), val=str(dataset / "images/val"), test=str(dataset / "images/test"))
    (output / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return len(closeups)


def main():
    parser = argparse.ArgumentParser(description="Tạo ảnh cận cảnh từ tập Train, giữ nguyên Validation và Test.")
    parser.add_argument("--dataset", type=Path, default=DATASET_DIR)
    parser.add_argument("--classes", type=Path, default=CLASSES_FILE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--per-class", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    count = create_closeups(args.dataset.resolve(), args.out.resolve(), args.per_class, args.seed,
                            classes_path=args.classes)
    print(f"Đã tạo {count} ảnh cận cảnh từ tập Train.")


if __name__ == "__main__":
    main()
