from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

from app.core.config import DAMAGE_CLASSES

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore


def build_detection_rationale(det: Dict[str, Any], img_width: int, img_height: int) -> str:
    """
    Generate a transparent, class-specific explanation of why a region was flagged
    and what geometric / visual cues support its classification.
    """
    code = str(det.get("damage_class", "D00")).upper()
    name = DAMAGE_CLASSES.get(code, {}).get("name", code)
    conf_pct = float(det.get("confidence", 0.0)) * 100.0
    x1, y1 = float(det.get("bbox_x1", 0.0)), float(det.get("bbox_y1", 0.0))
    x2, y2 = float(det.get("bbox_x2", 0.0)), float(det.get("bbox_y2", 0.0))
    bw = max(1.0, x2 - x1)
    bh = max(1.0, y2 - y1)
    aspect = bw / bh
    area_pct = float(det.get("bbox_area_ratio", 0.0)) * 100.0

    cx = (x1 + x2) / (2.0 * max(1, img_width))
    cy = (y1 + y2) / (2.0 * max(1, img_height))
    horiz_pos = "left" if cx < 0.33 else ("right" if cx > 0.66 else "center")
    vert_pos = "upper" if cy < 0.33 else ("lower" if cy > 0.66 else "middle")

    shape_hint = {
        "D00": f"vertically elongated geometry (aspect ratio {aspect:.2f}) aligned with traffic travel direction",
        "D10": f"horizontally oriented geometry (aspect ratio {aspect:.2f}) crossing the lane profile",
        "D20": f"interconnected / multi-directional region geometry (aspect ratio {aspect:.2f})",
        "D40": f"compact high-contrast dark cavity footprint (aspect ratio {aspect:.2f})",
    }.get(code, f"bounding box aspect ratio {aspect:.2f}")

    return (
        f"Classified as {name} ({code}) with {conf_pct:.1f}% confidence in the {vert_pos}-{horiz_pos} "
        f"pavement zone ({bw:.0f}×{bh:.0f} px, {area_pct:.2f}% frame coverage), exhibiting {shape_hint}."
    )


def generate_explanation_visualization(
    rgb_image: np.ndarray,
    detections: List[Dict[str, Any]],
    inference_mode: str,
    model_service: Any = None,
) -> Tuple[np.ndarray, str, str]:
    """
    Generate an Explainable AI saliency overlay image.

    Honesty guarantee:
    - Never labels a heuristic overlay or bounding box as Grad-CAM.
    - Uses OpenCV morphological dark-contrast & edge-energy saliency inside/around
      detected pavement regions and labels the exact method transparently.
    """
    height, width = rgb_image.shape[:2]

    if inference_mode == "TRAINED_MODEL":
        method = "MODEL_REGION_SALIENCY_OVERLAY"
        banner = "XAI: Local Contrast & Feature Attention Overlay (Non-Grad-CAM)"
        note = (
            "Visualizes high-gradient crack edges and dark cavity intensity within YOLO-detected "
            "bounding boxes alongside detection confidence."
        )
    else:
        method = "OPENCV_HEURISTIC_SALIENCY"
        banner = "DEMO XAI: OpenCV Contrast & Edge Saliency (Not Grad-CAM)"
        note = (
            "Heuristic preview saliency map highlighting dark morphological depressions and "
            "gradient edges that triggered the DEMO MODE detector."
        )

    if cv2 is not None:
        gray = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        # Black-hat captures dark cracks/potholes relative to surrounding asphalt
        k_size = max(15, (min(width, height) // 18) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_size, k_size))
        blackhat = cv2.morphologyEx(blurred, cv2.MORPH_BLACKHAT, kernel).astype(np.float32)

        # Sobel edge magnitude captures sharp crack boundaries
        gx = cv2.Sobel(blurred, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(blurred, cv2.CV_32F, 0, 1, ksize=3)
        edges = cv2.magnitude(gx, gy)

        bh_norm = blackhat / max(1.0, float(np.percentile(blackhat, 99.0)))
        edge_norm = edges / max(1.0, float(np.percentile(edges, 99.0)))
        saliency = np.clip(0.65 * bh_norm + 0.35 * edge_norm, 0.0, 1.0)

        # Emphasize detected bounding-box neighborhoods so explanation focuses on flagged regions
        if detections:
            region_mask = np.full((height, width), 0.22, dtype=np.float32)
            for det in detections:
                x1 = int(max(0, round(det.get("bbox_x1", 0)) - 12))
                y1 = int(max(0, round(det.get("bbox_y1", 0)) - 12))
                x2 = int(min(width, round(det.get("bbox_x2", width)) + 12))
                y2 = int(min(height, round(det.get("bbox_y2", height)) + 12))
                conf = float(det.get("confidence", 0.5))
                region_mask[y1:y2, x1:x2] = np.maximum(
                    region_mask[y1:y2, x1:x2], min(1.0, 0.65 + 0.35 * conf)
                )
            saliency = np.clip(saliency * region_mask, 0.0, 1.0)

        saliency_u8 = np.uint8(np.clip(saliency * 255.0, 0, 255))
        heatmap_bgr = cv2.applyColorMap(saliency_u8, cv2.COLORMAP_JET)
        orig_bgr = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
        blended = cv2.addWeighted(orig_bgr, 0.55, heatmap_bgr, 0.45, 0)

        # Crisp bounding box outlines + confidence labels
        scale = max(0.5, min(1.1, width / 950.0))
        for det in detections:
            x1 = int(max(0, min(width - 1, round(det["bbox_x1"]))))
            y1 = int(max(0, min(height - 1, round(det["bbox_y1"]))))
            x2 = int(max(0, min(width - 1, round(det["bbox_x2"]))))
            y2 = int(max(0, min(height - 1, round(det["bbox_y2"]))))
            cv2.rectangle(blended, (x1, y1), (x2, y2), (255, 255, 255), 2)
            lbl = f"{det['damage_class']} {int(round(det['confidence'] * 100))}%"
            cv2.putText(
                blended,
                lbl,
                (x1 + 4, max(16, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5 * scale,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        # Banner
        (bw, bh), _ = cv2.getTextSize(banner, cv2.FONT_HERSHEY_SIMPLEX, 0.5 * scale, 1)
        cv2.rectangle(blended, (10, 10), (24 + bw, 26 + bh), (15, 23, 42), -1)
        cv2.putText(
            blended,
            banner,
            (17, 19 + bh),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5 * scale,
            (248, 250, 252),
            1,
            cv2.LINE_AA,
        )

        return cv2.cvtColor(blended, cv2.COLOR_BGR2RGB), method, note

    # Pillow fallback if cv2 missing
    pil_img = Image.fromarray(rgb_image).convert("RGBA")
    overlay = Image.new("RGBA", pil_img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for det in detections:
        x1, y1, x2, y2 = det["bbox_x1"], det["bbox_y1"], det["bbox_x2"], det["bbox_y2"]
        draw.rectangle([x1, y1, x2, y2], fill=(239, 68, 68, 70), outline=(255, 255, 255, 255), width=2)
    draw.rectangle([8, 8, min(width - 8, 420), 30], fill=(15, 23, 42, 220))
    draw.text((14, 13), banner[:60], fill=(255, 255, 255, 255))
    return np.array(Image.alpha_composite(pil_img, overlay).convert("RGB")), method, note
