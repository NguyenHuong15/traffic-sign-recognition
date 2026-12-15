import argparse
from dataclasses import asdict
from functools import partial
import json
import os
from pathlib import Path
import sys

from detector import TemplateDetector, draw_detections, load_image
from signs import sample_image
from yolo import yolo_detector


THRESHOLDS = {"templates": 0.76, "yolo": 0.25, "api": 0.25}
DEFAULT_API_URL = "http://127.0.0.1:8000"


def recognize(image, engine, threshold):
    detections, _ = recognize_with_mode(image, engine, threshold)
    return detections


def recognize_with_mode(image, engine, threshold, source_path=None, *, api_url=DEFAULT_API_URL):
    if engine == "api":
        from api_client import detect_via_api

        return detect_via_api(image, threshold, api_url, source_path)
    detector = yolo_detector() if engine == "yolo" else TemplateDetector()
    return detector.detect(image, threshold), None


def main():
    parser = argparse.ArgumentParser(description="Nhận diện biển báo giao thông Việt Nam từ ảnh.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--image", type=Path, help="Đường dẫn đến ảnh đầu vào.")
    source.add_argument("--sample", action="store_true", help="Nhận diện trong ảnh minh họa tích hợp.")
    parser.add_argument("--engine", choices=tuple(THRESHOLDS), default="templates")
    parser.add_argument("--api-url", default=os.getenv("TRAFFIC_API_URL", DEFAULT_API_URL),
                        help="Địa chỉ gốc của FastAPI, mặc định http://127.0.0.1:8000.")
    parser.add_argument("--threshold", type=float, help="Điểm tối thiểu từ 0 đến 1.")
    parser.add_argument("--output", type=Path, help="Đường dẫn lưu ảnh có khung đánh dấu.")
    args = parser.parse_args()
    threshold = THRESHOLDS[args.engine] if args.threshold is None else args.threshold
    if not 0 < threshold <= 1:
        parser.error("--threshold phải lớn hơn 0 và nhỏ hơn hoặc bằng 1.")
    run = partial(recognize_with_mode, api_url=args.api_url)

    if args.image or args.sample:
        try:
            image = sample_image() if args.sample else load_image(args.image)
            detections, mode = run(image, args.engine, threshold, args.image)
            if args.output:
                draw_detections(image, detections).save(args.output)
        except Exception as error:
            parser.exit(1, f"Lỗi nhận diện. {error}\n")
        if mode is not None:
            print(f"API mode: {mode}", file=sys.stderr)
        print(json.dumps([asdict(detection) for detection in detections], ensure_ascii=False, indent=2))
        return

    if args.output:
        parser.error("--output cần --image hoặc --sample.")
    from interface import launch

    launch(run, args.engine, threshold, THRESHOLDS)


if __name__ == "__main__":
    main()
