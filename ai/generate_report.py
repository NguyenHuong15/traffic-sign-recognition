"""Create an exportable metrics table from measured validation and test runs."""

import csv
import json
from pathlib import Path


if __name__ == "__main__":
    root = Path("ai/results")
    columns = ("split", "weights", "imgsz", "precision", "recall", "mAP50", "mAP50-95")
    with (root/"results.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, columns, extrasaction="ignore")
        writer.writeheader()
        for split in ("val", "test"):
            writer.writerow(json.loads((root/f"{split}.json").read_text(encoding="utf-8")))
