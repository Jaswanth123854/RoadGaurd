import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import DAMAGE_CLASSES, YOLO_CLASS_ALIAS_MAP, settings

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore

logger = logging.getLogger(__name__)


class ModelNotReadyError(RuntimeError):
    """Raised when trained weights are missing and DEMO MODE fallback is disabled."""


@dataclass
class RawDetection:
    damage_class: str
    damage_name: str
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    bbox_area_ratio: float


@dataclass
class InferenceOutput:
    detections: List[RawDetection]
    inference_mode: str  # "TRAINED_MODEL" or "DEMO_MODE"
    model_name: str
    processing_time_ms: float


class RoadDamageModelService:
    """
    Modular YOLO road damage inference service.

    Loads trained Road Damage Dataset (RDD) YOLO weights when present.
    If trained weights are unavailable and ENABLE_DEMO_FALLBACK=True, runs a clearly
    labeled DEMO MODE computer-vision surface anomaly preview without fabricating
    deep learning accuracy claims.
    """

    def __init__(self) -> None:
        self._model: Any = None
        self._model_loaded: bool = False
        self._weights_found: bool = False
        self._inference_mode: str = "DEMO_MODE"
        self._model_name: str = "DEMO_MODE (CV Heuristic Preview - No Trained RDD Weights)"
        self._load_error: Optional[str] = None
        self.load_model()

    def load_model(self) -> None:
        weights_path: Path = settings.weights_path
        self._weights_found = weights_path.exists() and weights_path.is_file()

        if not self._weights_found:
            self._model = None
            self._model_loaded = False
            self._inference_mode = "DEMO_MODE"
            self._model_name = "DEMO_MODE (CV Heuristic Preview - No Trained RDD Weights)"
            self._load_error = (
                f"Trained weights not found at '{weights_path}'. "
                "See training/README.md to train or place rdd_yolov8.pt."
            )
            logger.warning(self._load_error)
            return

        try:
            from ultralytics import YOLO  # type: ignore

            model = YOLO(str(weights_path))
            # Verify class names map cleanly to road damage classes
            raw_names = getattr(model, "names", {}) or {}
            mapped_classes = {
                self._map_class_name(idx, name)
                for idx, name in raw_names.items()
                if self._map_class_name(idx, name) is not None
            }

            if not mapped_classes:
                raise ValueError(
                    f"Loaded weights '{weights_path.name}' do not contain recognized RDD classes "
                    "(expected D00, D10, D20, D40 or road damage labels)."
                )

            self._model = model
            self._model_loaded = True
            self._inference_mode = "TRAINED_MODEL"
            self._model_name = f"YOLOv8-RDD ({weights_path.name})"
            self._load_error = None
            logger.info("Loaded trained YOLO road damage model from %s", weights_path)
        except Exception as exc:
            self._model = None
            self._model_loaded = False
            self._inference_mode = "DEMO_MODE"
            self._model_name = "DEMO_MODE (CV Heuristic Preview - Model Load Fallback)"
            self._load_error = f"Failed to load YOLO weights: {exc}"
            logger.exception("Could not load YOLO weights from %s", weights_path)

    @property
    def is_model_loaded(self) -> bool:
        return self._model_loaded

    @property
    def weights_found(self) -> bool:
        return self._weights_found

    @property
    def inference_mode(self) -> str:
        return self._inference_mode

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def load_error(self) -> Optional[str]:
        return self._load_error

    @staticmethod
    def _map_class_name(class_idx: Any, raw_name: Any) -> Optional[str]:
        if raw_name is not None:
            key = str(raw_name).strip().lower()
            if key in YOLO_CLASS_ALIAS_MAP:
                return YOLO_CLASS_ALIAS_MAP[key]
            upper_key = str(raw_name).strip().upper()
            if upper_key in DAMAGE_CLASSES:
                return upper_key
        if class_idx in YOLO_CLASS_ALIAS_MAP:
            return YOLO_CLASS_ALIAS_MAP[class_idx]
        if str(class_idx) in YOLO_CLASS_ALIAS_MAP:
            return YOLO_CLASS_ALIAS_MAP[str(class_idx)]
        return None

    def predict(
        self,
        rgb_image: np.ndarray,
        conf_threshold: Optional[float] = None,
    ) -> InferenceOutput:
        start_time = time.perf_counter()
        conf = conf_threshold if conf_threshold is not None else settings.MODEL_CONFIDENCE_THRESHOLD
        height, width = rgb_image.shape[:2]
        img_area = float(max(1, width * height))

        if self._model_loaded and self._model is not None:
            results = self._model.predict(
                source=rgb_image,
                conf=conf,
                iou=settings.MODEL_IOU_THRESHOLD,
                imgsz=settings.MODEL_IMAGE_SIZE,
                verbose=False,
            )
            detections: List[RawDetection] = []
            if results:
                res = results[0]
                names = getattr(res, "names", getattr(self._model, "names", {})) or {}
                boxes = getattr(res, "boxes", None)
                if boxes is not None and len(boxes) > 0:
                    xyxy_list = boxes.xyxy.cpu().numpy()
                    conf_list = boxes.conf.cpu().numpy()
                    cls_list = boxes.cls.cpu().numpy()
                    for xyxy, score, cls_id in zip(xyxy_list, conf_list, cls_list):
                        cls_int = int(cls_id)
                        mapped = self._map_class_name(cls_int, names.get(cls_int))
                        if mapped is None:
                            continue
                        x1, y1, x2, y2 = [float(v) for v in xyxy]
                        x1 = max(0.0, min(float(width), x1))
                        y1 = max(0.0, min(float(height), y1))
                        x2 = max(0.0, min(float(width), x2))
                        y2 = max(0.0, min(float(height), y2))
                        box_area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
                        detections.append(
                            RawDetection(
                                damage_class=mapped,
                                damage_name=DAMAGE_CLASSES[mapped]["name"],
                                confidence=round(float(score), 4),
                                bbox_x1=round(x1, 2),
                                bbox_y1=round(y1, 2),
                                bbox_x2=round(x2, 2),
                                bbox_y2=round(y2, 2),
                                bbox_area_ratio=round(box_area / img_area, 6),
                            )
                        )
            elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            return InferenceOutput(
                detections=detections,
                inference_mode="TRAINED_MODEL",
                model_name=self._model_name,
                processing_time_ms=elapsed_ms,
            )

        if not settings.ENABLE_DEMO_FALLBACK:
            raise ModelNotReadyError(
                self._load_error
                or "Trained YOLO weights are not configured and DEMO MODE fallback is disabled."
            )

        detections = self._run_demo_cv_heuristic(rgb_image, conf_threshold=conf)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        return InferenceOutput(
            detections=detections,
            inference_mode="DEMO_MODE",
            model_name=self._model_name,
            processing_time_ms=elapsed_ms,
        )

    def _run_demo_cv_heuristic(
        self, rgb_image: np.ndarray, conf_threshold: float = 0.25
    ) -> List[RawDetection]:
        """
        Deterministic OpenCV/NumPy image-analysis preview used ONLY in DEMO MODE when
        trained RDD weights are unavailable. Analyzes dark depressions and edge clusters
        in the uploaded image rather than returning random boxes.
        """
        height, width = rgb_image.shape[:2]
        img_area = float(max(1, width * height))

        # Convert to grayscale
        if cv2 is not None:
            gray = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            # Local dark contrast (black-hat highlights cracks & potholes darker than road surface)
            kernel_size = max(15, (min(width, height) // 18) | 1)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
            blackhat = cv2.morphologyEx(blurred, cv2.MORPH_BLACKHAT, kernel)

            mean_bh = float(np.mean(blackhat))
            std_bh = float(np.std(blackhat))
            thresh_val = max(24.0, min(120.0, mean_bh + 2.1 * std_bh))
            _, binary = cv2.threshold(blackhat, thresh_val, 255, cv2.THRESH_BINARY)

            close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
            closed = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, close_k)
            contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            candidates: List[RawDetection] = []
            min_box_area = img_area * 0.0025
            max_box_area = img_area * 0.45

            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                box_area = float(w * h)
                if box_area < min_box_area or box_area > max_box_area:
                    continue
                if w < 14 or h < 14:
                    continue

                roi_bh = blackhat[y : y + h, x : x + w]
                roi_cnt_area = float(cv2.contourArea(cnt))
                fill_ratio = roi_cnt_area / max(1.0, box_area)
                aspect_ratio = float(w) / float(max(1, h))
                intensity_strength = float(np.percentile(roi_bh, 90)) / 255.0

                # Classify geometry into RDD classes as a visual heuristic
                if fill_ratio > 0.42 and 0.55 <= aspect_ratio <= 1.85 and box_area >= img_area * 0.006:
                    damage_class = "D40"  # Pothole-like compact dark region
                elif aspect_ratio >= 2.0:
                    damage_class = "D10"  # Transverse-like horizontal linear feature
                elif aspect_ratio <= 0.55:
                    damage_class = "D00"  # Longitudinal-like vertical linear feature
                else:
                    damage_class = "D20"  # Irregular/webbed crack cluster

                # Heuristic confidence capped reasonably so it's honest for preview
                conf = round(min(0.88, max(0.32, 0.35 + 0.55 * intensity_strength)), 4)
                if conf < conf_threshold:
                    continue

                candidates.append(
                    RawDetection(
                        damage_class=damage_class,
                        damage_name=DAMAGE_CLASSES[damage_class]["name"],
                        confidence=conf,
                        bbox_x1=float(x),
                        bbox_y1=float(y),
                        bbox_x2=float(x + w),
                        bbox_y2=float(y + h),
                        bbox_area_ratio=round(box_area / img_area, 6),
                    )
                )

            candidates.sort(key=lambda d: d.confidence * (d.bbox_area_ratio ** 0.25), reverse=True)
            return self._non_max_suppression(candidates[:15], iou_thresh=0.4)[:6]

        # Pure NumPy gradient fallback if OpenCV is not installed yet
        gray_f = (
            0.299 * rgb_image[:, :, 0]
            + 0.587 * rgb_image[:, :, 1]
            + 0.114 * rgb_image[:, :, 2]
        ).astype(np.float32)
        gy, gx = np.gradient(gray_f)
        grad_mag = np.hypot(gx, gy)
        threshold = float(np.mean(grad_mag) + 2.2 * np.std(grad_mag))
        mask = grad_mag > max(18.0, threshold)
        if float(np.mean(mask)) < 0.01:
            return []
        ys, xs = np.where(mask)
        if len(xs) < 25:
            return []
        x1, x2 = float(np.percentile(xs, 15)), float(np.percentile(xs, 85))
        y1, y2 = float(np.percentile(ys, 15)), float(np.percentile(ys, 85))
        box_area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        if box_area < img_area * 0.004:
            return []
        return [
            RawDetection(
                damage_class="D20",
                damage_name=DAMAGE_CLASSES["D20"]["name"],
                confidence=0.52,
                bbox_x1=round(x1, 2),
                bbox_y1=round(y1, 2),
                bbox_x2=round(x2, 2),
                bbox_y2=round(y2, 2),
                bbox_area_ratio=round(box_area / img_area, 6),
            )
        ]

    @staticmethod
    def _non_max_suppression(
        detections: List[RawDetection], iou_thresh: float = 0.4
    ) -> List[RawDetection]:
        kept: List[RawDetection] = []
        for candidate in detections:
            overlap = False
            for existing in kept:
                ix1 = max(candidate.bbox_x1, existing.bbox_x1)
                iy1 = max(candidate.bbox_y1, existing.bbox_y1)
                ix2 = min(candidate.bbox_x2, existing.bbox_x2)
                iy2 = min(candidate.bbox_y2, existing.bbox_y2)
                inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                area_a = max(1.0, (candidate.bbox_x2 - candidate.bbox_x1) * (candidate.bbox_y2 - candidate.bbox_y1))
                area_b = max(1.0, (existing.bbox_x2 - existing.bbox_x1) * (existing.bbox_y2 - existing.bbox_y1))
                iou = inter / (area_a + area_b - inter)
                if iou > iou_thresh:
                    overlap = True
                    break
            if not overlap:
                kept.append(candidate)
        return kept


_model_service: Optional[RoadDamageModelService] = None


def get_model_service() -> RoadDamageModelService:
    global _model_service
    if _model_service is None:
        _model_service = RoadDamageModelService()
    return _model_service
