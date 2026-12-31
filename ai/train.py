"""Train YOLOv8n on VNTS. Run from the project root with python -m ai.train."""

import argparse
from pathlib import Path
import torch
from ultralytics import YOLO
from .augment_dataset import training_augmentation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("ai/datasets/data.yaml"))
    parser.add_argument("--model", default="yolov8n.pt")
    parser.add_argument("--project", type=Path, default=Path("ai/runs"))
    parser.add_argument("--name", default="vnts-baseline")
    parser.add_argument("--profile", choices=("baseline", "tuned"), default="baseline")
    parser.add_argument("--epochs", type=int, default=35)
    parser.add_argument("--fraction", type=float, default=1)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=12)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--freeze", type=int, default=7)
    parser.add_argument("--save-period", type=int, default=-1)
    parser.add_argument("--threads", type=int, default=5)
    parser.add_argument("--lr0", type=float, default=None, help="Initial learning rate override.")
    parser.add_argument("--no-amp", action="store_true", help="Train in full precision.")
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    tuned = args.profile == "tuned"
    lr0 = args.lr0 if args.lr0 is not None else (.0015 if tuned else .002)
    YOLO(args.model).train(
        data=str(args.data.resolve()), project=str(args.project.resolve()), name=args.name, epochs=args.epochs,
        fraction=args.fraction, imgsz=args.imgsz, batch=args.batch, device=args.device, workers=0, seed=42,
        freeze=args.freeze, save_period=args.save_period, amp=not args.no_amp,
        optimizer="AdamW", lr0=lr0,
        warmup_epochs=.5 if tuned else 3., **training_augmentation(args.profile),
    )


if __name__ == "__main__":
    main()
