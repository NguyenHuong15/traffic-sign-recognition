"""Select the fusion parameters on validation and compare both detectors on Test."""
from collections import Counter
import hashlib
import itertools
import json
from app import load_image
from .cache_proposals import ROOT, MODEL, FLOOR, dataset
from .dataset_common import AI_DIR, CLASSES_FILE, dump_json, load_classes
from .evaluate_quality import average_precision, match, rates, bootstrap_f1
from .refiner import WEIGHTS, combine, evidence

CODES = [r["yolo_name"] for r in load_classes(CLASSES_FILE)]
SETTINGS = WEIGHTS.with_suffix(".json")
REPORT = AI_DIR / "results/refiner.json"


def collect(split):
    predictions = json.loads((ROOT / f"{split}-proposals.json").read_text())
    frames = []
    for part, path, labels, group in dataset():
        if part != split:
            continue
        with load_image(path) as image:
            truth = [(code, [v * image.size[i % 2] for i, v in enumerate(box)]) for code, box in labels]
            rows = [(code, score, box, evidence(image, code, score, box))
                    for code, score, box in predictions.pop(path.name)]
            frames.append((group, truth, rows))
    assert not predictions
    return frames


def measure(frames, params=None, detailed=False):
    ap_frames = []
    hits, extras, total, groups = Counter(), Counter(), Counter(), {}
    excluded = 0
    for group, truth, rows in frames:
        predictions = []
        for code, score, box, vote in rows:
            if code not in CODES:
                excluded += int(score >= .25)
                continue
            if params:
                code, score = combine(code, score, vote, **params)
            predictions.append((code, score, box))
        matches = match([p for p in predictions if p[1] >= .25], truth)
        tp = sum(int(ok) for _, _, ok in matches)
        counts = groups.setdefault(group, [0, 0, 0])
        counts[0] += tp
        counts[1] += len(matches) - tp
        counts[2] += len(truth) - tp
        for code, _, correct in matches:
            (hits if correct else extras)[code] += 1
        total.update(code for code, _ in truth)
        if detailed:
            ap_frames.append({"truth": truth, "detector": {"ap": predictions}})
    result = rates(hits.total(), extras.total(), total.total() - hits.total())
    if detailed:
        ap = average_precision(ap_frames, "detector", CODES, total)
        result.update(images=len(frames), groups=len(groups), boxes=total.total(), excluded=excluded,
                      f1_interval=bootstrap_f1(groups), **ap)
        for code in CODES:
            result["classes"][code].update(rates(hits[code], extras[code], total[code] - hits[code]))
    return result


def main():
    validation = collect("val")
    before = measure(validation, detailed=True)
    options = []
    for power, minimum, discount in itertools.product((.4, .5, .6, .7), (.45, .65, .8, .9), (0, .3, .6, .9)):
        params = dict(power=power, minimum=minimum, discount=discount)
        options.append({"params": params, **measure(validation, params)})
    # Prefer high F1 with a precision loss of at most one percentage point.
    valid = [o for o in options if o["precision"] >= before["precision"] - .01]
    best = max(valid, key=lambda o: (o["f1"], o["precision"]))
    if best["f1"] <= before["f1"]:
        raise ValueError("No validation improvement")
    params = best["params"]
    after = measure(validation, params, True)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    report = {"model": MODEL.name, "model_sha256": digest(MODEL), "refiner_sha256": digest(WEIGHTS),
              "train_images": 1948, "train_boxes": 4458, "train_samples": 17832, "classes": CODES,
              "threshold": .25, "iou": .5, "floor": FLOOR, "params": params,
              "val": {"before": before, "after": after}, "search": options}
    dump_json(ROOT / "validation.json", report)
    print("Validation", params, before["f1"], after["f1"], flush=True)
    test = collect("test")
    report["test"] = {"before": measure(test, detailed=True), "after": measure(test, params, True)}
    dump_json(REPORT, report)
    dump_json(SETTINGS, params)
    print("Test", report["test"]["before"]["f1"], report["test"]["after"]["f1"])


if __name__ == "__main__":
    main()
