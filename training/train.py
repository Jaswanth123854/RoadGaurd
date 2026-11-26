"""
Train a YOLOv8 road damage detection model on the prepared Road Damage Dataset (RDD).

Usage:
  python train.py --data rdd_dataset.yaml --model yolov8s.pt --epochs 50 --imgsz 640 --batch 16
"""

import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO


def train_model(
    data_yaml: Path,
    base_model: str,
    epochs: int,
    imgsz: int,
    batch: int,
    device: str,
    run_name: str,
    deploy_to_backend: bool,
) -> Path:
    if not data_yaml.exists():
        raise FileNotFoundError(f"Dataset YAML not found: {data_yaml}")

    model = YOLO(base_model)
    project_dir = Path(__file__).resolve().parent / "runs"
    weights_dir = Path(__file__).resolve().parent / "weights"
    weights_dir.mkdir(parents=True, exist_ok=True)

    results = model.train(
        data=str(data_yaml.resolve()),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device=device if device != "auto" else None,
        project=str(project_dir),
        name=run_name,
        exist_ok=True,
        patience=15,
        save=True,
        plots=True,
    )

    best_weights = Path(results.save_dir) / "weights" / "best.pt"
    exported_path = weights_dir / "rdd_yolov8.pt"

    if best_weights.exists():
        shutil.copy2(best_weights, exported_path)
        print(f"Saved trained weights to: {exported_path}")

        if deploy_to_backend:
            backend_weights = (
                Path(__file__).resolve().parent.parent / "backend" / "weights" / "rdd_yolov8.pt"
            )
            backend_weights.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(best_weights, backend_weights)
            print(f"Deployed trained weights to backend: {backend_weights}")
    else:
        print("Training completed, but best.pt was not found in run output.")

    return exported_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Train YOLOv8 on Road Damage Dataset (RDD)")
    parser.add_argument("--data", type=Path, default=Path("rdd_dataset.yaml"))
    parser.add_argument("--model", type=str, default="yolov8s.pt", help="Pretrained YOLO checkpoint")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", type=str, default="auto", help="'0' for GPU, 'cpu', or 'auto'")
    parser.add_argument("--name", type=str, default="rdd_yolov8_train")
    parser.add_argument("--no-deploy", action="store_true", help="Do not copy best.pt into backend/weights")
    args = parser.parse_args()

    train_model(
        data_yaml=args.data,
        base_model=args.model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        run_name=args.name,
        deploy_to_backend=not args.no_deploy,
    )


if __name__ == "__main__":
    main()
