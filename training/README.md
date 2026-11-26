# RoadGuard AI — Dataset & Model Training Guide

This module trains a YOLOv8 object detection model on the **Road Damage Dataset (RDD2022)** for the four target pavement damage classes:

| Code | Class ID | Damage Category |
|------|----------|-----------------|
| `D00` | `0` | Longitudinal Cracks |
| `D10` | `1` | Transverse Cracks |
| `D20` | `2` | Alligator Cracks |
| `D40` | `3` | Potholes |

---

## 1. Obtaining the Road Damage Dataset (RDD2022)

1. Download the **RDD2022** dataset from the official repository or dataset mirror:
   - Official GitHub: <https://github.com/sekilab/RoadDamageDetector>
   - Or download a YOLO-formatted RDD2022 subset from Roboflow Universe / Kaggle.
2. Extract the raw images and annotations into a temporary folder, for example:
   ```text
   raw_rdd/
   ├── images/
   └── annotations/   # Pascal VOC .xml or YOLO .txt files
   ```

---

## 2. Preparing Train / Val / Test Splits

Run `prepare_dataset.py` from inside `RoadGuard-AI/training/`:

```bash
python prepare_dataset.py --raw-images /path/to/raw_rdd/images --raw-labels /path/to/raw_rdd/annotations --output ../dataset
```

This creates:
```text
dataset/
├── images/
│   ├── train/
│   ├── val/
│   └── test/
└── labels/
    ├── train/
    ├── val/
    └── test/
```

---

## 3. Training Locally (GPU Recommended)

Activate the backend virtual environment (which already includes `ultralytics` and `torch`) and run:

```bash
..\backend\.venv\Scripts\python.exe train.py --data rdd_dataset.yaml --model yolov8s.pt --epochs 50 --imgsz 640 --batch 16
```

- Trained checkpoints and training curves are saved under `training/runs/rdd_yolov8_train/`.
- The best checkpoint is automatically copied to `training/weights/rdd_yolov8.pt` and `backend/weights/rdd_yolov8.pt`.

---

## 4. Training on Google Colab (Free T4 GPU)

If you prefer training in Google Colab:

```python
!pip install ultralytics
from ultralytics import YOLO

# Upload or mount Google Drive containing dataset/ and rdd_dataset.yaml
model = YOLO("yolov8s.pt")
model.train(data="/content/rdd_dataset.yaml", epochs=50, imgsz=640, batch=16)
```

Download `runs/detect/train/weights/best.pt`, rename it to `rdd_yolov8.pt`, and place it in:
```text
RoadGuard-AI/backend/weights/rdd_yolov8.pt
```

Restart the FastAPI backend. `/api/health` and the dashboard banner will automatically switch from **DEMO MODE** to **Trained YOLO Model Active**.

---

## 5. Evaluating Trained Weights

Never guess or fabricate mAP, precision, or recall. Run genuine evaluation on your held-out split:

```bash
..\backend\.venv\Scripts\python.exe evaluate.py --weights weights/rdd_yolov8.pt --data rdd_dataset.yaml --split test
```

Real metrics are printed to the console and saved to `training/runs/evaluation_metrics.json`.
