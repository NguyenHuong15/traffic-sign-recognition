"""Match detections to labeled test boxes for interpretable TP/FP/FN counts."""

from collections import Counter


def overlap(a, b):
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(0, right-left) * max(0, bottom-top)
    area_a = (a[2]-a[0]) * (a[3]-a[1])
    area_b = (b[2]-b[0]) * (b[3]-b[1])
    return intersection / (area_a + area_b - intersection)


def error_counts(detections, targets):
    remaining = targets.copy()
    counts = Counter()
    for item in sorted(detections, key=lambda row: row.score, reverse=True):
        iou, index = max(((overlap(item.box, box), i) for i, (code, box) in enumerate(remaining)
                          if item.code == code), default=(0, -1))
        if iou < .5:
            counts[item.code, "false_positive"] += 1
        else:
            counts[item.code, "true_positive"] += 1
            remaining.pop(index)
    for code, _ in remaining:
        counts[code, "false_negative"] += 1
    return counts
