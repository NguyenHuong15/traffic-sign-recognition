"""Measure detection quality and score reliability on one VNTS holdout."""

import argparse
import csv
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import blake2b, file_digest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from app import box_iou, load_image
from . import dataset_common as data


THRESHOLDS = (.05, .15, .25, .35, .45, .55, .65, .75, .85, .90, .95)
OPERATING_POINT = .25
IOU = .50
RAW_FLOOR = .005
TRACKS = ("image", "video", "camera", "checkpoint_52")


class CachedSession:
    """Reuse the exact same logits for threshold sweeps within one frame."""

    def __init__(self, session, cache):
        self.session = session
        self.cache = cache

    def __getattr__(self, name):
        return getattr(self.session, name)

    def run(self, output_names, feeds):
        pixels = next(iter(feeds.values()))
        key = self, blake2b(memoryview(pixels), digest_size=16).digest()
        if key not in self.cache:
            self.cache[key] = self.session.run(output_names, feeds)
        return self.cache[key]


def match(detections, truth, iou=IOU):
    remaining = defaultdict(list)
    for code, box in truth:
        remaining[code].append(box)
    matched = []
    for code, score, box in sorted(detections, key=lambda item: -item[1]):
        candidates = remaining[code]
        overlap, index = max(((box_iou(box, other), index) for index, other in enumerate(candidates)),
                             default=(0, -1))
        correct = overlap >= iou
        if correct:
            candidates.pop(index)
        matched.append((code, score, correct))
    return matched


def rates(tp, fp, fn):
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


def reliability(predictions):
    bins = [[] for _ in range(10)]
    for _, score, correct in predictions:
        bins[min(9, int(score * 10))].append((score, correct))
    rows = []
    for i, bucket in enumerate(bins):
        mean_score, precision = np.asarray(bucket).mean(axis=0).tolist() if bucket else (None, None)
        rows.append({"from": i / 10, "to": (i + 1) / 10, "n": len(bucket),
                     "mean_score": mean_score, "precision": precision})
    if not predictions:
        return {"n": 0, "mean_score": None, "ece": None, "brier": None, "bins": rows}
    return {"n": len(predictions), "mean_score": float(np.mean([s for _, s, _ in predictions])),
            "ece": sum(row["n"] * abs(row["mean_score"] - row["precision"]) for row in rows if row["n"])
            / len(predictions), "brier": float(np.mean([(score - correct) ** 2 for _, score, correct in predictions])),
            "bins": rows}


def bootstrap_f1(group_counts):
    groups = np.asarray(list(group_counts.values()))
    rng = np.random.default_rng(42)
    picks = rng.integers(len(groups), size=(2000, len(groups)))
    tp, fp, fn = groups[picks].sum(axis=1).T
    values = np.divide(2 * tp, 2 * tp + fp + fn, out=np.zeros(len(tp)), where=(2 * tp + fp + fn) > 0)
    return np.percentile(values, [2.5, 97.5]).tolist()


def average_precision(frames, track, codes, ground_counts):
    """Average the 101-point precision envelope over classes present in Test."""
    steps = np.linspace(0, 1, 101)
    class_aps = {code: [] for code in codes if ground_counts[code]}
    for overlap in np.linspace(.50, .95, 10):
        by_code = defaultdict(list)
        for frame in frames:
            for code, score, matched in match(frame[track]["ap"], frame["truth"], overlap):
                by_code[code].append((score, matched))
        for code, values in class_aps.items():
            ranked = sorted(by_code[code], reverse=True, key=lambda row: row[0])
            if not ranked:
                values.append(0.)
                continue
            scores, flags = np.asarray(ranked).T
            ends = np.r_[scores[1:] != scores[:-1], True]
            tp = np.cumsum(flags)[ends]
            recall = tp / ground_counts[code]
            precision = tp / np.arange(1, len(ranked) + 1)[ends]
            best_precision = np.maximum.accumulate(precision[::-1])[::-1]
            positions = np.searchsorted(recall, steps)
            values.append(float(np.r_[best_precision, 0.][positions].mean()))
    return {"mAP50": float(np.mean([values[0] for values in class_aps.values()])),
            "mAP50_95": float(np.mean(list(class_aps.values()))),
            "classes": {code: {"AP50": values[0], "AP50_95": float(np.mean(values))}
                        for code, values in class_aps.items()}}


def summarize(frames, track, codes, ground_counts):
    sweep = []
    for threshold in THRESHOLDS:
        correct, wrong, out_of_scope = Counter(), Counter(), Counter()
        per_detection, groups = [], defaultdict(lambda: np.zeros(3, dtype=int))
        for frame in frames:
            items = frame[track][str(threshold)]
            in_scope = [item for item in items if item[0] in codes]
            out_of_scope.update(item[0] for item in items if item[0] not in codes)
            matches = match(in_scope, frame["truth"])
            hits = sum(item[2] for item in matches)
            groups[frame["group"]] += (hits, len(matches) - hits, len(frame["truth"]) - hits)
            correct.update(code for code, _, matched in matches if matched)
            wrong.update(code for code, _, matched in matches if not matched)
            per_detection.extend(matches)
        tp, fp = correct.total(), wrong.total()
        sweep.append({"threshold": threshold, "excluded_outputs": out_of_scope.total(),
                      **rates(tp, fp, ground_counts.total() - tp)})
        if threshold == OPERATING_POINT:
            details = {"by_class": {code: {"labels": ground_counts[code],
                                           **rates(correct[code], wrong[code], ground_counts[code] - correct[code])}
                                     for code in codes}, "excluded_by_code": dict(out_of_scope),
                       "reliability": reliability(per_detection), "f1_group_bootstrap_95": bootstrap_f1(groups)}
    return {"sweep": sweep, **details}


def camera_jpeg(image):
    width = min(640, image.width)
    with image.resize((width, round(image.height * width / image.width)), Image.Resampling.BILINEAR) as frame:
        with BytesIO() as stream:
            frame.save(stream, format="JPEG", quality=80)
            stream.seek(0)
            with Image.open(stream) as compressed:
                return compressed.convert("RGB")


def readings(items, aliases, scale=(1., 1.)):
    return [(aliases.get(item.code, item.code), float(item.score),
             tuple(value * scale[i % 2] for i, value in enumerate(item.box))) for item in items]


def measure(root, classes_path, dml_device):
    import onnxruntime as ort
    from ai import inference, photo_signs
    from backend.core.config import settings
    from backend.services.detection_service import detect_with_model, detect_camera_pixels

    if dml_device is not None and "DmlExecutionProvider" not in ort.get_available_providers():
        raise ValueError("Install ONNX Runtime with DirectML support or omit --dml-device.")

    classes = data.load_classes(classes_path)
    codes = {row["yolo_name"] for row in classes}
    aliases = {row["source_code"]: row["yolo_name"] for row in data.load_classes(data.AI_DIR / "full_classes.json")}
    images = data.index_files(root / "images/test", set(data.IMAGE_FORMATS))
    labels = data.index_files(root / "labels/test", {".txt"})
    with (root / "split_manifest.csv").open(encoding="utf-8", newline="") as file:
        groups = {row["image"]: row["group_id"] for row in csv.DictReader(file) if row["split"] == "test"}
    if not images or images.keys() != labels.keys() or set(groups) != {path.name for path in images.values()}:
        raise ValueError("Test images, labels and split manifest must match.")
    settings.detection_mode = "model"
    paths = {"video": settings.model_path, "image": settings.image_model_path or settings.model_path,
             "checkpoint_52": data.AI_DIR / "weights/vnts-yolo11m-v6.onnx"}
    if any(path is None or path.suffix.lower() != ".onnx" for path in paths.values()):
        raise ValueError("Set the ONNX weight paths used by the backend in .env.")

    create_session = ort.InferenceSession
    cache, sessions = {}, {}
    face_cache, color_cache = {}, {}
    check_face, propose_colors = photo_signs.verify_face, photo_signs.color_sign_boxes
    load_detector = lru_cache(maxsize=None)(inference.get_detector.__wrapped__)

    def session(path, sess_options=None, providers=None):
        if dml_device is not None:
            sess_options.enable_mem_pattern = False
            sess_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            providers = [("DmlExecutionProvider", {"device_id": dml_device}), "CPUExecutionProvider"]
        wrapped = create_session(path, sess_options=sess_options, providers=providers)
        sessions[str(Path(path).name)] = wrapped.get_providers()
        return CachedSession(wrapped, cache)

    def cached_face(image, box, proposal):
        key = id(image), tuple(box), proposal
        if key not in face_cache:
            face_cache[key] = check_face(image, box, proposal)
        return face_cache[key]

    def cached_colors(image):
        key = id(image)
        if key not in color_cache:
            color_cache[key] = tuple(propose_colors(image))
        return color_cache[key]

    frames = []
    with (patch.object(ort, "InferenceSession", session),
          patch.object(inference, "get_detector", load_detector),
          patch.object(photo_signs, "verify_face", cached_face),
          patch.object(photo_signs, "color_sign_boxes", cached_colors)):
        print(f"Loading weights for {len(images)} Test frames", flush=True)
        video = load_detector(paths["video"])
        photo_checkpoint = inference.get_photo_yolo_detector()
        for count, (key, path) in enumerate(images.items(), 1):
            cache.clear()
            face_cache.clear()
            color_cache.clear()
            boxes = data.read_labels(labels[key], len(classes))
            with load_image(path) as image, camera_jpeg(image) as compressed:
                truth = [(classes[box.class_id]["yolo_name"],
                          tuple(value * image.size[i % 2] for i, value in enumerate(box.corners))) for box in boxes]
                frame = {"group": groups[path.name], "truth": truth, **{name: {} for name in TRACKS}}
                scale = tuple(a / b for a, b in zip(image.size, compressed.size, strict=True))
                raw = {"video": readings(video.detect(image, RAW_FLOOR), aliases),
                       "checkpoint_52": readings(photo_checkpoint.detect(image, RAW_FLOOR), aliases)}
                for name, items in raw.items():
                    frame[name]["ap"] = [item for item in items if item[0] in codes]
                for threshold in THRESHOLDS:
                    k = str(threshold)
                    for name, items in raw.items():
                        frame[name][k] = [item for item in items if item[1] >= threshold]
                    frame["image"][k] = readings(detect_with_model(image, threshold, still_image=True), aliases)
                    frame["camera"][k] = readings(detect_camera_pixels(compressed, threshold), aliases, scale)
            frames.append(frame)
            if count == 1 or count % 25 == 0 or count == len(images):
                print(f"Test {count}/{len(images)}", flush=True)

    ground_counts = Counter(code for frame in frames for code, _ in frame["truth"])
    models = {}
    for name, path in paths.items():
        with path.open("rb") as file:
            digest = file_digest(file, "sha256").hexdigest()
        models[name] = {"path": path.as_posix(), "bytes": path.stat().st_size, "sha256": digest}
    result = {"dataset": root.as_posix(), "classes": classes_path.as_posix(), "test_images": len(images),
              "test_groups": len(set(groups.values())), "test_boxes": ground_counts.total(), "iou": IOU,
              "classes_present": len(ground_counts), "classes_without_test_labels": sorted(codes - ground_counts.keys()),
              "operating_point": OPERATING_POINT, "raw_ap_score_floor": RAW_FLOOR, "models": models,
              "providers": sessions, "tracks": {name: summarize(frames, name, sorted(codes), ground_counts)
                                                 for name in TRACKS}}
    for name in ("video", "checkpoint_52"):
        result["tracks"][name]["raw_ap"] = average_precision(frames, name, codes, ground_counts)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("var/vnts-retrain/dataset"))
    parser.add_argument("--classes", type=Path, default=Path("var/vnts-retrain/classes.json"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dml-device", type=int)
    args = parser.parse_args()
    report = measure(args.dataset, args.classes, args.dml_device)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    data.dump_json(args.out, report)
    for name, values in report["tracks"].items():
        current = next(row for row in values["sweep"] if row["threshold"] == OPERATING_POINT)
        print(name, current, flush=True)


if __name__ == "__main__":
    main()
