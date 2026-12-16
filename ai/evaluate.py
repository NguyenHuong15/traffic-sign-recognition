"""Evaluate a checkpoint and export real aggregate and class metrics."""

import argparse
import json
from pathlib import Path
import torch
from ultralytics import YOLO


def evaluate(model_path, split, output, data="ai/datasets/data.yaml", imgsz=320, device="cpu"):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(5)
    result = YOLO(model_path).val(data=str(Path(data).resolve()), split=split, imgsz=imgsz, device=device,
                                  batch=16, workers=0, plots=True, verbose=False,
                                  project=str(output.resolve()), name=split, exist_ok=True)
    metrics = {"weights": Path(model_path).name, "split": split, "imgsz": imgsz, "device": device,
               "precision": float(result.box.mp), "recall": float(result.box.mr),
               "mAP50": float(result.box.map50), "mAP50-95": float(result.box.map),
               "speed_ms": result.speed, "classes": {}}
    for index, class_id in enumerate(result.box.ap_class_index):
        precision, recall, map50, mean_ap = result.box.class_result(index)
        metrics["classes"][result.names[int(class_id)]] = {
            key: float(value) for key, value in zip(("precision", "recall", "mAP50", "mAP50-95"),
                                                   (precision, recall, map50, mean_ap))
        }
    (output / f"{split}.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics


def main(default_split="val"):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="ai/models/best.pt")
    parser.add_argument("--data", default="ai/datasets/data.yaml")
    parser.add_argument("--split", choices=("val", "test"), default=default_split)
    parser.add_argument("--out", default="ai/results")
    parser.add_argument("--imgsz", type=int, default=320)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    evaluate(args.model, args.split, args.out, args.data, args.imgsz, args.device)


if __name__ == "__main__":
    main()
