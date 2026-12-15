"""Select models only by validation mAP50-95."""

import argparse
import csv
import json
from pathlib import Path


def compare(runs):
    rows = []
    for run in runs:
        with (run / "results.csv").open(encoding="utf-8", newline="") as file:
            best = max(csv.DictReader(file), key=lambda row: float(row["metrics/mAP50-95(B)"]))
        rows.append({"run": run.name, "epoch": int(best["epoch"]),
                     "val_mAP50": float(best["metrics/mAP50(B)"]), "val_mAP50-95": float(best["metrics/mAP50-95(B)"])})
    return sorted(rows, key=lambda row: row["val_mAP50-95"], reverse=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("ai/results/comparison.json"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(compare(args.runs), indent=2) + "\n", encoding="utf-8")
