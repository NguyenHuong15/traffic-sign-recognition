"""Measure the deployed detector on VNTS labels at a fixed confidence threshold."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter

from app import box_iou, load_image

from .dataset_common import (
    CLASSES_FILE, DATASET_DIR, IMAGE_FORMATS, dump_json, index_files, load_classes, read_labels,
)


def evaluate(detector, dataset: Path, split: str, threshold: float, iou: float = .5, *,
             classes_path: Path = CLASSES_FILE):
    classes = load_classes(classes_path)
    images = index_files(dataset / "images" / split, set(IMAGE_FORMATS))
    labels = index_files(dataset / "labels" / split, {".txt"})
    if not images or images.keys() != labels.keys():
        raise ValueError(f"Ảnh và nhãn trong tập {split} không khớp hoặc tập rỗng.")
    counts, correct, extra = Counter(), Counter(), Counter()
    times = []
    for key, path in images.items():
        with load_image(path) as image:
            started = perf_counter()
            detections = detector(image, threshold)
            times.append((perf_counter() - started) * 1000)
            boxes = read_labels(labels[key], len(classes))
            candidates = [
                (
                    classes[box.class_id]["yolo_name"],
                    tuple(value * image.size[i % 2] for i, value in enumerate(box.corners)),
                )
                for box in boxes
            ]
        counts.update(code for code, _ in candidates)
        for item in sorted(detections, key=lambda row: -row.score):
            match = max(
                ((box_iou(item.box, box), i) for i, (code, box) in enumerate(candidates) if code == item.code),
                default=(0, -1),
            )
            if match[0] >= iou:
                correct[item.code] += 1
                candidates.pop(match[1])
            else:
                extra[item.code] += 1
    true_positives = sum(correct.values())
    false_positives = sum(extra.values())
    total = sum(counts.values())
    return {
        "split": split,
        "images": len(images),
        "threshold": threshold,
        "iou": iou,
        "ground_truth": total,
        "true_positives": true_positives,
        "false_positives": false_positives,
        "precision": true_positives / max(1, true_positives + false_positives),
        "recall": true_positives / max(1, total),
        "p50_ms": round(median(times), 2),
        "classes": {
            code: {"ground_truth": counts[code], "true_positives": correct[code], "false_positives": extra[code]}
            for code in dict.fromkeys([*(row["yolo_name"] for row in classes), *extra])
        },
    }


def main():
    from ai.inference import get_detector
    from backend.core.config import settings
    from backend.services.detection_service import detect_with_model

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--dataset", type=Path, default=DATASET_DIR)
    parser.add_argument("--classes", type=Path, default=CLASSES_FILE)
    parser.add_argument("--split", choices=("val", "test"), default="test")
    parser.add_argument("--threshold", type=float, default=.25)
    parser.add_argument("--still-image", action="store_true", help="Use the still-image API inference path.")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than zero and at most one")

    settings.model_path = args.model
    get_detector(settings.model_path)
    report = evaluate(
        lambda image, threshold: detect_with_model(image, threshold, still_image=args.still_image),
        args.dataset, args.split, args.threshold, classes_path=args.classes,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    dump_json(args.out, {"model": args.model.name, "still_image": args.still_image, **report})


if __name__ == "__main__":
    main()
