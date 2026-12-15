"""Measure end-to-end ONNX detection on the local CPU after warmup."""

import argparse
import json
from pathlib import Path
import platform
from statistics import mean
from time import perf_counter
from detector import load_image
from .inference import get_detector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path("ai/models/best.onnx"))
    parser.add_argument("--out", type=Path, default=Path("ai/results/benchmark.json"))
    parser.add_argument("--count", type=int, default=30)
    args = parser.parse_args()
    images = sorted(Path("ai/datasets/images/test").glob("*.jpg"))[:max(1, args.count)]
    detector = get_detector(args.model)
    with load_image(images[0]) as image:
        for _ in range(4):
            detector.detect(image, .25)
    durations = []
    for path in images:
        with load_image(path) as image:
            start = perf_counter()
            detector.detect(image, .25)
            durations.append(perf_counter() - start)
    result = {"checkpoint": args.model.name, "provider": "CPUExecutionProvider", "system": platform.platform(),
              "processor": platform.processor(), "images": len(durations), "p50_ms": sorted(durations)[len(durations)//2]*1000,
              "mean_ms": mean(durations)*1000, "fps": 1/mean(durations),
              "includes": "letterbox, ONNX inference and NMS, excludes disk decoding"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
