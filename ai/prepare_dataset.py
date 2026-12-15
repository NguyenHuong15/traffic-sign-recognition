"""Clean VNTS annotations and create a reproducible YOLO train/val/test split."""

import argparse
import csv
import json
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

if __package__:
    from . import dataset_common as data
else:
    import dataset_common as data


EDITS = data.AI_DIR / "label_corrections.json"
REPORT = "preparation_report.json"
SOURCE_NOTE = """# Nguồn dữ liệu

Bản dẫn xuất của **Vietnam Road Signs Dataset (VNTS), phiên bản 8** do Data Palpating Team
thu thập, Thanh Hiep Vo ghi tên người tạo phiên bản và Mai Tam công bố trên Kaggle.
[VNTS trên Kaggle](https://www.kaggle.com/datasets/maitam/vietnamese-traffic-signs/versions/8)

Ảnh và nhãn dẫn xuất theo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
ZIP gốc có SHA-256 `052bc980a7206f8ddd1ec2e59098dbd60a42036d3c7f7384ace4fe6416cbaa76`.

Các thay đổi gồm lọc lớp, sửa nhãn đã đối chiếu trên ảnh, giới hạn khung trong mép ảnh,
loại ảnh trùng và chia lại các tập. Tên ảnh giữ nguyên như nguồn. Xem `split_manifest.csv`
để tra ảnh thuộc tập nào và `preparation_report.json` để xem kết quả làm sạch.
"""


@dataclass
class Entry:
    image: Path
    source_boxes: list[data.Box]
    boxes: list[data.Box]
    fingerprint: data.Fingerprint


def load_entries(source: Path, classes: list[dict], edits: dict, report: dict) -> list[Entry]:
    source_codes = (source / "classes.txt").read_text(encoding="utf-8-sig").splitlines()
    source_codes = [code.strip() for code in source_codes if code.strip()]
    mapping = {source_codes.index(item["source_code"]): item["class_id"] for item in classes}
    images = data.index_files(source / "images", set(data.IMAGE_FORMATS))
    labels = data.index_files(source / "labels", {".txt"})
    counts = Counter(source_images=len(images), source_label_files=len(labels))
    changes = report["changes"]
    for key in sorted(labels.keys() - images.keys()):
        changes.append({"file": labels[key].name, "action": "orphan_label"})
        counts["orphan_labels"] += 1
    entries = []
    for key, image in images.items():
        label = labels.get(key)
        if label is None:
            counts["missing_labels"] += 1
            changes.append({"file": image.name, "action": "missing_label"})
            continue
        rows = label.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        counts["source_label_rows"] += sum(bool(row.strip()) for row in rows)
        for edit in edits.pop(label.name, []):
            before = edit.get("before")
            after = edit["after"]
            if before is None:
                rows.append(after)
                index = len(rows) - 1
            else:
                index = edit["line"] - 1
                if not 0 <= index < len(rows) or rows[index].split() != before.split():
                    raise ValueError(f"{label.name}:{index + 1}: nội dung gốc không khớp bản sửa VNTS v8.")
                rows[index] = after
            counts["manual_label_edits"] += 1
            changes.append({"file": label.name, "line": index + 1, "action": "manual_label_edit",
                            "before": before, "after": after, "reason": edit["reason"]})
        boxes = {}
        invalid = False
        for number, row in enumerate(rows, 1):
            if not row.strip():
                continue
            try:
                box, clipped = data.parse_box(row, len(source_codes), clip=0.02)
            except ValueError as error:
                invalid = True
                counts["invalid_label_rows"] += 1
                changes.append({"file": label.name, "line": number, "action": "invalid_label", "detail": str(error)})
                continue
            if clipped:
                counts["clipped_boxes"] += 1
                changes.append({"file": label.name, "line": number, "action": "clip_box",
                                "before": row, "after": box.yolo_row()})
            serialized = box.yolo_row()
            if serialized in boxes:
                counts["duplicate_label_rows"] += 1
                changes.append({"file": label.name, "line": number, "action": "duplicate_label_row"})
            boxes[serialized] = box
        if invalid:
            counts["images_with_invalid_labels"] += 1
            continue
        selected = [replace(box, class_id=mapping[box.class_id]) for box in boxes.values() if box.class_id in mapping]
        try:
            fingerprint = data.fingerprint(image)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            counts["invalid_images"] += 1
            changes.append({"file": image.name, "action": "invalid_image", "detail": str(error)})
            continue
        if not selected:
            counts["images_without_selected_classes"] += 1
        entries.append(Entry(image, list(boxes.values()), sorted(selected), fingerprint))
    if edits:
        raise ValueError(f"Không tìm thấy nhãn cần sửa: {', '.join(edits)}")
    report["counts"] = counts
    return entries


def box_iou(first: data.Box, second: data.Box) -> float:
    x1, y1, x2, y2 = first.corners
    u1, v1, u2, v2 = second.corners
    intersection = max(0, min(x2, u2) - max(x1, u1)) * max(0, min(y2, v2) - max(y1, v1))
    return intersection / (first.width * first.height + second.width * second.height - intersection)


def matching_annotations(first: list[data.Box], second: list[data.Box]) -> bool:
    if len(first) != len(second):
        return False
    remaining = second.copy()
    for box in first:
        overlaps = [(box_iou(box, candidate), index) for index, candidate in enumerate(remaining)
                    if candidate.class_id == box.class_id]
        overlap, index = max(overlaps, default=(0.0, -1))
        if overlap < 0.75:
            return False
        remaining.pop(index)
    return True


def neighboring_frame(first: Entry, second: Entry) -> bool:
    a, b = first.image.stem, second.image.stem
    if not (a.isascii() and a.isdecimal() and b.isascii() and b.isdecimal() and 0 < int(b) - int(a) <= 2):
        return False
    if abs(first.fingerprint.aspect - second.fingerprint.aspect) > 0.03:
        return False
    # The same small sign can move several box widths between dashcam frames.
    return any(
        box.class_id == other.class_id
        and abs(box.x - other.x) <= 0.14 and abs(box.y - other.y) <= 0.11
        and 0.5 * box.width <= other.width <= 2 * box.width
        and 0.5 * box.height <= other.height <= 2 * box.height
        for box in first.source_boxes for other in second.source_boxes
    ) and data.thumbnail_difference(first.fingerprint, second.fingerprint) <= 36


def group_entries(entries: list[Entry], report: dict) -> list[list[Entry]]:
    parents = list(range(len(entries)))
    neighbors = [set() for _ in entries]

    def root(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for right, second in enumerate(entries):
        for left in range(right):
            first = entries[left]
            exact = first.fingerprint.digest == second.fingerprint.digest
            similar = exact or data.similar_frames(first.fingerprint, second.fingerprint)
            if similar or (right - left <= 2 and neighboring_frame(first, second)):
                parents[root(right)] = root(left)
            if exact or (similar and data.thumbnail_difference(first.fingerprint, second.fingerprint) <= 5.5
                         and matching_annotations(first.boxes, second.boxes)):
                neighbors[left].add(right)
                neighbors[right].add(left)

    # Prefer the richer annotation and then the higher resolution for identical images.
    groups = defaultdict(list)
    kept = set()
    eligible = [index for index, entry in enumerate(entries) if entry.boxes]
    priority = sorted(eligible, key=lambda i: (-len(entries[i].boxes),
                      -entries[i].image.stat().st_size, entries[i].image.name))
    for index in priority:
        entry = entries[index]
        duplicate = neighbors[index] & kept
        if duplicate:
            other = entries[min(duplicate)]
            exact = entry.fingerprint.digest == other.fingerprint.digest
            action = "exact_duplicate" if exact else "near_duplicate"
            report["counts"][action] += 1
            report["changes"].append({"file": entry.image.name, "action": action,
                                      "kept": other.image.name,
                                      "annotations_agree": matching_annotations(entry.boxes, other.boxes)})
            continue
        kept.add(index)
        groups[root(index)].append(entry)
    return [sorted(group, key=lambda entry: entry.image.name) for _, group in sorted(groups.items())]


def assign_splits(groups: list[list[Entry]], class_count: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    if len(groups) < len(data.SPLITS):
        raise ValueError("Không đủ nhóm ảnh để tạo ba tập.")
    features = np.zeros((len(groups), 1 + class_count), dtype=int)
    for index, group in enumerate(groups):
        features[index, 0] = len(group)
        for entry in group:
            for class_id in {box.class_id for box in entry.boxes}:
                features[index, class_id + 1] += 1
    totals = features.sum(axis=0)
    if np.any(totals == 0):
        missing = np.flatnonzero(totals[1:] == 0).tolist()
        raise ValueError(f"Không có ảnh hợp lệ cho class_id {missing}.")

    target = np.outer(data.RATIOS, totals)
    class_weights = np.r_[18.0, np.ones(class_count) / class_count] / np.square(totals)
    weights = class_weights / np.asarray(data.RATIOS)[:, None]
    present = features[:, 1:] > 0
    rarity = present / present.sum(axis=0)
    priority = features[:, 0] / totals[0] + 0.1 * rarity.sum(axis=1)
    rng = np.random.default_rng(seed)
    best_score = (float("inf"), float("inf"))
    for _ in range(192):
        counts = np.zeros_like(target, dtype=int)
        assignment = np.empty(len(groups), dtype=int)
        for index in np.argsort(-priority * rng.uniform(0.5, 1.5, size=len(groups))):
            feature = features[index]
            # Compare the change in squared deviation for each possible placement.
            cost = np.sum(feature * (2 * (counts - target) + feature) * weights, axis=1)
            coverage_gain = (counts[:, 1:] == 0) @ rarity[index]
            split = int(np.argmin(cost - 0.10 * coverage_gain))
            counts[split] += feature
            assignment[index] = split
        missing = int(np.count_nonzero(counts[:, 1:] == 0))
        score = (missing, float(np.sum(np.square(counts - target) * weights)))
        if score < best_score:
            best_score, best_assignment, best_counts = score, assignment, counts
    return best_assignment, best_counts


def write_dataset(stage: Path, groups: list[list[Entry]], assignment: np.ndarray, classes: list[dict], report: dict) -> None:
    for split in data.SPLITS:
        (stage / "images" / split).mkdir(parents=True)
        (stage / "labels" / split).mkdir(parents=True)
    with (stage / "split_manifest.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("image", "split", "group_id"))
        for group_id, (group, split_id) in enumerate(zip(groups, assignment, strict=True), 1):
            split = data.SPLITS[split_id]
            for entry in group:
                name = entry.image.name
                shutil.copyfile(entry.image, stage / "images" / split / name)
                target = stage / "labels" / split / f"{entry.image.stem}.txt"
                target.write_text("".join(f"{box.yolo_row()}\n" for box in entry.boxes), encoding="utf-8")
                writer.writerow((name, split, group_id))
    (stage / "data.yaml").write_text(yaml.safe_dump(data.yolo_config(classes), sort_keys=False), encoding="utf-8")
    (stage / "SOURCE.md").write_text(SOURCE_NOTE, encoding="utf-8")
    data.dump_json(stage / REPORT, report)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=data.SOURCE_DIR)
    parser.add_argument("--output", type=Path, default=data.DATASET_DIR)
    parser.add_argument("--classes", type=Path, default=data.CLASSES_FILE)
    parser.add_argument("--edits", type=Path, default=EDITS, help="Các sửa đổi nhãn đã đối chiếu với ảnh gốc.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--replace", action="store_true", help="Tạo lại thư mục đã sinh bằng script này.")
    args = parser.parse_args()

    try:
        source, output = args.source.resolve(), args.output.resolve()
        if source.is_relative_to(output) or output.is_relative_to(source):
            raise ValueError("Thư mục đầu ra phải nằm ngoài thư mục dữ liệu gốc.")
        if output.exists() and not (args.replace and (output / REPORT).is_file()):
            raise ValueError(f"Đầu ra đã tồn tại: {output}. Dùng --replace cho bộ dữ liệu đã được tạo bằng script.")
        classes = data.load_classes(args.classes)
        edits = json.loads(args.edits.read_text(encoding="utf-8-sig"))
        report = {"source": "maitam/vietnamese-traffic-signs", "source_version": 8,
                  "seed": args.seed, "target_ratios": dict(zip(data.SPLITS, data.RATIOS)), "changes": []}
        print("Đang kiểm tra ảnh và nhãn nguồn...", flush=True)
        entries = load_entries(source, classes, edits, report)
        print(f"Đang tìm các nhóm trong {len(entries)} ảnh nguồn...", flush=True)
        groups = group_entries(entries, report)
        assignment, counts = assign_splits(groups, len(classes), args.seed)
        report["counts"]["retained_images"] = int(counts[:, 0].sum())
        report["counts"]["retained_boxes"] = sum(len(entry.boxes) for group in groups for entry in group)
        report["counts"]["groups"] = len(groups)
        report["largest_group"] = max(map(len, groups))
        report["splits"] = {split: {"images": int(row[0]), "missing_classes": np.flatnonzero(row[1:] == 0).tolist()}
                            for split, row in zip(data.SPLITS, counts, strict=True)}
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
            stage = Path(temporary) / "dataset"
            backup = Path(temporary) / "previous"
            write_dataset(stage, groups, assignment, classes, report)
            if args.replace and (output / REPORT).is_file():
                output.rename(backup)
            try:
                stage.rename(output)
            except OSError:
                if backup.exists():
                    backup.rename(output)
                raise
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Lỗi chuẩn bị dữ liệu: {error}\n")

    for split, summary in report["splits"].items():
        print(f"{split}: {summary['images']} ảnh; lớp vắng: {summary['missing_classes']}")
    print(f"Bộ dữ liệu YOLO: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
