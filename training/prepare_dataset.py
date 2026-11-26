"""
Prepare Road Damage Dataset (RDD / RDD2022) into YOLO train/val/test splits.

Supports:
  1. Pascal VOC XML annotations (standard RDD2022 format)
  2. Existing YOLO .txt label files

Example usage:
  python prepare_dataset.py --raw-images ./raw/images --raw-labels ./raw/annotations --output ../dataset
"""

import argparse
import random
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple

CLASS_TO_ID: Dict[str, int] = {
    "D00": 0,
    "D10": 1,
    "D20": 2,
    "D40": 3,
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def convert_voc_xml_to_yolo(xml_path: Path) -> List[str]:
    """Parse a Pascal VOC XML file and convert target RDD classes to YOLO lines."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    size = root.find("size")
    if size is None:
        return []

    img_w = float(size.findtext("width", default="0"))
    img_h = float(size.findtext("height", default="0"))
    if img_w <= 0 or img_h <= 0:
        return []

    yolo_lines: List[str] = []
    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip().upper()
        if name not in CLASS_TO_ID:
            continue
        bndbox = obj.find("bndbox")
        if bndbox is None:
            continue

        xmin = max(0.0, float(bndbox.findtext("xmin", default="0")))
        ymin = max(0.0, float(bndbox.findtext("ymin", default="0")))
        xmax = min(img_w, float(bndbox.findtext("xmax", default="0")))
        ymax = min(img_h, float(bndbox.findtext("ymax", default="0")))

        bw = max(0.0, xmax - xmin)
        bh = max(0.0, ymax - ymin)
        if bw <= 1 or bh <= 1:
            continue

        x_center = (xmin + bw / 2.0) / img_w
        y_center = (ymin + bh / 2.0) / img_h
        norm_w = bw / img_w
        norm_h = bh / img_h

        cls_id = CLASS_TO_ID[name]
        yolo_lines.append(f"{cls_id} {x_center:.6f} {y_center:.6f} {norm_w:.6f} {norm_h:.6f}")

    return yolo_lines


def prepare_splits(
    raw_images_dir: Path,
    raw_labels_dir: Path,
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.20,
    seed: int = 42,
) -> Tuple[int, int, int]:
    """Organize images and converted YOLO labels into train/val/test directories."""
    if not raw_images_dir.exists():
        raise FileNotFoundError(f"Raw images directory not found: {raw_images_dir}")

    images = sorted(
        [p for p in raw_images_dir.rglob("*") if p.suffix.lower() in IMAGE_EXTENSIONS]
    )
    if not images:
        raise ValueError(f"No images found under {raw_images_dir}")

    random.seed(seed)
    random.shuffle(images)

    n_total = len(images)
    n_train = int(n_total * train_ratio)
    n_val = int(n_total * val_ratio)

    splits = {
        "train": images[:n_train],
        "val": images[n_train : n_train + n_val],
        "test": images[n_train + n_val :],
    }

    for split_name, split_files in splits.items():
        img_out = output_dir / "images" / split_name
        lbl_out = output_dir / "labels" / split_name
        img_out.mkdir(parents=True, exist_ok=True)
        lbl_out.mkdir(parents=True, exist_ok=True)

        for img_path in split_files:
            shutil.copy2(img_path, img_out / img_path.name)

            xml_candidate = raw_labels_dir / f"{img_path.stem}.xml"
            txt_candidate = raw_labels_dir / f"{img_path.stem}.txt"
            target_txt = lbl_out / f"{img_path.stem}.txt"

            if xml_candidate.exists():
                lines = convert_voc_xml_to_yolo(xml_candidate)
                target_txt.write_text("\n".join(lines), encoding="utf-8")
            elif txt_candidate.exists():
                shutil.copy2(txt_candidate, target_txt)
            else:
                # Negative sample (clean road) -> empty label file
                target_txt.write_text("", encoding="utf-8")

    return len(splits["train"]), len(splits["val"]), len(splits["test"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare RDD dataset for YOLO training.")
    parser.add_argument("--raw-images", type=Path, required=True, help="Directory containing raw road images")
    parser.add_argument("--raw-labels", type=Path, required=True, help="Directory containing XML or YOLO TXT labels")
    parser.add_argument("--output", type=Path, default=Path("../dataset"), help="Output dataset directory")
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    n_tr, n_va, n_te = prepare_splits(
        args.raw_images,
        args.raw_labels,
        args.output,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        seed=args.seed,
    )
    print(f"Prepared dataset splits -> train: {n_tr}, val: {n_va}, test: {n_te}")


if __name__ == "__main__":
    main()
