"""Cache unmodified ONNX detections for the validation and test comparisons."""
import csv
import json
from pathlib import Path
from app import load_image, YoloDetector
from .dataset_common import (AI_DIR, SOURCE_DIR, CLASSES_FILE, DATASET_DIR,
                             dump_json, load_classes, parse_box)

ROOT = Path("var/refiner")
MODEL = Path("ai/weights/vnts-31-yolo11m.onnx")
FLOOR = .005


def dataset():
    """Use the published assignment, even if label edits would change a fresh split."""
    source = (SOURCE_DIR / "classes.txt").read_text(encoding="utf-8-sig").splitlines()
    mapping = {source.index(c["source_code"]): c["yolo_name"] for c in load_classes(CLASSES_FILE)}
    edits = json.loads((AI_DIR / "label_corrections.json").read_text(encoding="utf-8-sig"))
    with (DATASET_DIR / "split_manifest.csv").open(encoding="utf-8") as manifest:
        rows = list(csv.DictReader(manifest))
    assert len({r["image"] for r in rows}) == len(rows)
    assert len({(r["split"], r["group_id"]) for r in rows}) == len({r["group_id"] for r in rows})
    for row in rows:
        path = SOURCE_DIR / "images" / row["image"]
        label = (SOURCE_DIR / "labels" / path.name).with_suffix(".txt")
        lines = label.read_text(encoding="utf-8-sig").splitlines()
        for edit in edits.get(label.name, []):
            if "before" in edit:
                index = edit["line"] - 1
                assert lines[index].split() == edit["before"].split()
                lines[index] = edit["after"]
            else:
                lines.append(edit["after"])
        boxes = {parse_box(line, len(source), clip=.02)[0] for line in lines if line.strip()}
        truth = [(mapping[b.class_id], b.corners) for b in sorted(boxes) if b.class_id in mapping]
        yield row["split"], path, truth, row["group_id"]


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    detector = YoloDetector(MODEL, {})
    print(detector.codes, flush=True)
    for split in ("val", "test"):
        predictions = {}
        images = [path for part, path, _, _ in dataset() if part == split]
        for i, path in enumerate(images, 1):
            with load_image(path) as image:
                predictions[path.name] = [(d.code, d.score, d.box) for d in detector.detect(image, FLOOR)]
            if i % 50 == 0:
                print(split, i, len(images), flush=True)
        dump_json(ROOT / f"{split}-proposals.json", predictions)


if __name__ == "__main__":
    main()
