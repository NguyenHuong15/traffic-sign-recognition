"""Reproducible simulated stress tests on labeled, held-out VNTS photos."""

import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from detector import load_image
from .analyze_errors import error_counts
from .dataset_common import load_classes, read_labels, CLASSES_FILE
from .inference import get_detector


def perturb(image, condition, boxes):
    if condition == "original":
        return image.copy()
    if condition == "dim":
        return ImageEnhance.Brightness(image).enhance(.42)
    if condition == "blur":
        return image.filter(ImageFilter.GaussianBlur(2))
    if condition == "low_resolution":
        return image.resize((image.width // 3, image.height // 3)).resize(image.size, Image.Resampling.BILINEAR)
    output = image.copy()
    draw = ImageDraw.Draw(output)
    if condition == "rain":
        random = Random(42)
        for _ in range(180):
            x, y = random.randrange(image.width), random.randrange(image.height)
            draw.line((x, y, x+4, y+18), fill=(190, 202, 210), width=1)
    else:
        for _, (left, top, right, bottom) in boxes:
            draw.rectangle((left, top, left+(right-left)*.35, bottom), fill="#727878")
    return output


def run(model, count, output):
    classes = load_classes(CLASSES_FILE)
    root = Path("ai/datasets")
    paths = sorted((root/"images/test").glob("*.jpg"))
    selected = Random(42).sample(paths, min(count, len(paths)))
    detector = get_detector(model)
    conditions = ("original", "dim", "blur", "low_resolution", "rain", "occlusion")
    counts = {name: Counter() for name in conditions}
    for path in selected:
        with load_image(path) as image:
            labels = read_labels(root/"labels/test"/f"{path.stem}.txt", len(classes))
            targets = [(classes[label.class_id]["yolo_name"], tuple(value * size for value, size in
                         zip(label.corners, (image.width, image.height, image.width, image.height)))) for label in labels]
            for condition in conditions:
                with perturb(image, condition, targets) as variant:
                    counts[condition].update(error_counts(detector.detect(variant, .25), targets))
    keys = ("true_positive", "false_positive", "false_negative")
    rows = {}
    for condition, count_by_class in counts.items():
        totals = {key: sum(value for (_, name), value in count_by_class.items() if name == key) for key in keys}
        denominator = totals["true_positive"] + totals["false_negative"]
        rows[condition] = {**totals, "recall_at_threshold": totals["true_positive"]/denominator if denominator else 0,
                           "by_class": {item["yolo_name"]: {key: count_by_class[item["yolo_name"], key] for key in keys}
                                        for item in classes}}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"seed": 42, "confidence": .25, "iou": .5, "images": [path.name for path in selected],
                                  "simulated": True, "conditions": rows}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path("ai/models/best.onnx"))
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--out", type=Path, default=Path("ai/results/conditions.json"))
    args = parser.parse_args()
    run(args.model, args.count, args.out)
