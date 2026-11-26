"""
Evaluate a trained RoadGuard AI YOLO model on the validation or test split
and save genuine evaluation metrics to JSON.

Usage:
  python evaluate.py --weights weights/rdd_yolov8.pt --data rdd_dataset.yaml --split test
"""

import argparse
import json
from pathlib import Path

from ultralytics import YOLO


def evaluate_model(weights_path: Path, data_yaml: Path, split: str, imgsz: int) -> dict:
    if not weights_path.exists():
        raise FileNotFoundError(
            f"Trained weights not found at {weights_path}. Run train.py first."
        )
    if not data_yaml.exists():
        raise FileNotFoundError(f"Dataset YAML not found at {data_yaml}")

    model = YOLO(str(weights_path))
    metrics = model.val(data=str(data_yaml.resolve()), split=split, imgsz=imgsz)

    box = metrics.box
    summary = {
        "weights": str(weights_path),
        "split": split,
        "precision": round(float(box.mp), 4),
        "recall": round(float(box.mr), 4),
        "mAP50": round(float(box.map50), 4),
        "mAP50_95": round(float(box.map), 4),
        "per_class_ap50": {
            str(model.names[idx]): round(float(ap), 4)
            for idx, ap in enumerate(box.ap50)
            if idx in model.names
        },
    }

    output_file = Path(__file__).resolve().parent / "runs" / "evaluation_metrics.json"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Saved evaluation results to {output_file}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate trained RoadGuard AI YOLO model")
    parser.add_argument("--weights", type=Path, default=Path("weights/rdd_yolov8.pt"))
    parser.add_argument("--data", type=Path, default=Path("rdd_dataset.yaml"))
    parser.add_argument("--split", type=str, default="test", choices=["val", "test"])
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    evaluate_model(args.weights, args.data, args.split, args.imgsz)


if __name__ == "__main__":
    main()
