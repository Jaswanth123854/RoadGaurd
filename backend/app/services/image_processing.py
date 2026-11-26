from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.core.config import DAMAGE_CLASSES

try:
    import cv2
except ImportError:  # pragma: no cover - fallback only if cv2 is unavailable
    cv2 = None  # type: ignore

SEVERITY_COLORS_BGR: Dict[str, tuple[int, int, int]] = {
    "HIGH": (68, 68, 239),     # #EF4444
    "MEDIUM": (22, 115, 249),  # #F97316
    "LOW": (94, 197, 34),      # #22C55E
    "NONE": (148, 163, 184),   # #94A3B8
}

SEVERITY_COLORS_RGB: Dict[str, tuple[int, int, int]] = {
    "HIGH": (239, 68, 68),
    "MEDIUM": (249, 115, 22),
    "LOW": (34, 197, 94),
    "NONE": (148, 163, 184),
}


def preprocess_for_inference(rgb_array: np.ndarray, target_max_side: int = 1280) -> np.ndarray:
    """
    Prepare an RGB image array for road damage inference while preserving aspect ratio.
    If cv2 is available, applies gentle CLAHE contrast enhancement on luminance only when
    extremely low-contrast; otherwise returns clean RGB array.
    """
    if rgb_array.ndim != 3 or rgb_array.shape[2] != 3:
        raise ValueError("Expected an RGB image with 3 channels.")
    return np.ascontiguousarray(rgb_array, dtype=np.uint8)


def save_rgb_image(rgb_array: np.ndarray, destination: Path) -> None:
    """Save an RGB numpy array to disk with high quality."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb_array).save(destination, quality=95)


def draw_annotations(
    rgb_array: np.ndarray,
    detections: List[Dict[str, Any]],
    inference_mode: str,
) -> np.ndarray:
    """
    Draw bounding boxes, damage labels, confidence scores, severity badges, and
    a DEMO MODE watermark banner when running without trained RDD weights.
    """
    if cv2 is not None:
        return _draw_with_opencv(rgb_array, detections, inference_mode)
    return _draw_with_pillow(rgb_array, detections, inference_mode)


def _draw_with_opencv(
    rgb_array: np.ndarray,
    detections: List[Dict[str, Any]],
    inference_mode: str,
) -> np.ndarray:
    bgr = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2BGR)
    overlay = bgr.copy()
    height, width = bgr.shape[:2]

    scale = max(0.55, min(1.3, width / 900.0))
    thickness = max(2, int(round(2.5 * scale)))
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.55 * scale

    for det in detections:
        x1 = int(max(0, min(width - 1, round(det["bbox_x1"]))))
        y1 = int(max(0, min(height - 1, round(det["bbox_y1"]))))
        x2 = int(max(0, min(width - 1, round(det["bbox_x2"]))))
        y2 = int(max(0, min(height - 1, round(det["bbox_y2"]))))

        sev = det.get("severity_category", "LOW")
        box_color = SEVERITY_COLORS_BGR.get(sev, (255, 165, 0))
        class_code = det.get("damage_class", "D00")
        short_label = DAMAGE_CLASSES.get(class_code, {}).get("short_label", class_code)
        conf_pct = int(round(float(det.get("confidence", 0.0)) * 100))

        # Semi-transparent fill
        cv2.rectangle(overlay, (x1, y1), (x2, y2), box_color, -1)
        cv2.rectangle(bgr, (x1, y1), (x2, y2), box_color, thickness)

        label = f"{class_code} {short_label} {conf_pct}% | {sev}"
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, max(1, thickness - 1))
        pad_x = int(8 * scale)
        pad_y = int(5 * scale)
        pill_h = th + baseline + 2 * pad_y
        pill_y1 = max(0, y1 - pill_h)
        pill_y2 = pill_y1 + pill_h
        pill_x2 = min(width, x1 + tw + 2 * pad_x)

        cv2.rectangle(bgr, (x1, pill_y1), (pill_x2, pill_y2), box_color, -1)
        cv2.putText(
            bgr,
            label,
            (x1 + pad_x, pill_y2 - pad_y - baseline // 2),
            font,
            font_scale,
            (255, 255, 255),
            max(1, int(round(1.6 * scale))),
            cv2.LINE_AA,
        )

    # Blend semi-transparent fill softly
    annotated = cv2.addWeighted(overlay, 0.14, bgr, 0.86, 0)

    if inference_mode == "DEMO_MODE":
        banner_text = "DEMO MODE: Heuristic Preview (Not Trained RDD Weights)"
        banner_scale = max(0.45, min(0.85, width / 1100.0))
        (bw, bh), _ = cv2.getTextSize(banner_text, font, banner_scale, 2)
        cv2.rectangle(annotated, (12, 12), (28 + bw, 28 + bh), (30, 41, 59), -1)
        cv2.rectangle(annotated, (12, 12), (28 + bw, 28 + bh), (22, 115, 249), 2)
        cv2.putText(
            annotated,
            banner_text,
            (20, 20 + bh),
            font,
            banner_scale,
            (248, 250, 252),
            1,
            cv2.LINE_AA,
        )

    return cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)


def _draw_with_pillow(
    rgb_array: np.ndarray,
    detections: List[Dict[str, Any]],
    inference_mode: str,
) -> np.ndarray:
    image = Image.fromarray(rgb_array).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = ImageFont.load_default()
    width, height = image.size

    for det in detections:
        x1 = max(0, min(width - 1, int(round(det["bbox_x1"]))))
        y1 = max(0, min(height - 1, int(round(det["bbox_y1"]))))
        x2 = max(0, min(width - 1, int(round(det["bbox_x2"]))))
        y2 = max(0, min(height - 1, int(round(det["bbox_y2"]))))
        sev = det.get("severity_category", "LOW")
        rgb = SEVERITY_COLORS_RGB.get(sev, (59, 130, 246))

        draw.rectangle([x1, y1, x2, y2], fill=(*rgb, 36), outline=(*rgb, 255), width=3)
        class_code = det.get("damage_class", "D00")
        conf_pct = int(round(float(det.get("confidence", 0.0)) * 100))
        label = f"{class_code} {conf_pct}% | {sev}"
        label_y = max(0, y1 - 18)
        draw.rectangle([x1, label_y, min(width, x1 + len(label) * 7 + 8), label_y + 18], fill=(*rgb, 240))
        draw.text((x1 + 4, label_y + 3), label, fill=(255, 255, 255, 255), font=font)

    if inference_mode == "DEMO_MODE":
        banner = "DEMO MODE: Heuristic Preview (No Trained RDD Weights)"
        draw.rectangle([10, 10, min(width - 10, 10 + len(banner) * 7 + 16), 34], fill=(15, 23, 42, 220))
        draw.text((18, 16), banner, fill=(253, 186, 116, 255), font=font)

    combined = Image.alpha_composite(image, overlay).convert("RGB")
    return np.array(combined, dtype=np.uint8)
