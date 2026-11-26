import json
from dataclasses import dataclass
from typing import Dict, List, Tuple

from app.core.config import DAMAGE_CLASSES


@dataclass
class SeverityConfig:
    """Configurable weights for the explainable heuristic severity scoring engine."""

    max_area_points: float = 30.0
    area_saturation_ratio: float = 0.12
    max_confidence_points: float = 15.0
    max_multiplicity_points: float = 10.0
    multiplicity_step: float = 2.5
    max_density_points: float = 10.0
    density_saturation_ratio: float = 0.25
    low_threshold: float = 40.0
    high_threshold: float = 70.0


DEFAULT_SEVERITY_CONFIG = SeverityConfig()


def classify_severity_level(
    score: float, config: SeverityConfig = DEFAULT_SEVERITY_CONFIG
) -> str:
    """Map numeric severity score [0, 100] to LOW, MEDIUM, or HIGH."""
    if score >= config.high_threshold:
        return "HIGH"
    if score >= config.low_threshold:
        return "MEDIUM"
    return "LOW"


def calculate_detection_severity(
    damage_class: str,
    confidence: float,
    bbox_area_ratio: float,
    total_regions: int,
    total_damage_area_ratio: float,
    config: SeverityConfig = DEFAULT_SEVERITY_CONFIG,
) -> Tuple[float, str, List[Dict[str, object]], str]:
    """
    Calculate an explainable preliminary severity score (0-100) for one detected region.

    Factors:
      1. Damage type intrinsic risk weight (up to 35 pts)
      2. Relative bounding box area ratio (up to 30 pts)
      3. Model detection confidence (up to 15 pts)
      4. Multi-region density across the image (up to 20 pts)
    """
    class_meta = DAMAGE_CLASSES.get(damage_class)
    base_risk = float(class_meta["base_risk_weight"]) if class_meta else 20.0
    damage_label = class_meta["name"] if class_meta else damage_class

    clamped_area = max(0.0, min(1.0, float(bbox_area_ratio)))
    area_norm = min(1.0, clamped_area / config.area_saturation_ratio)
    area_points = round((area_norm ** 0.65) * config.max_area_points, 2)

    clamped_conf = max(0.0, min(1.0, float(confidence)))
    confidence_points = round(clamped_conf * config.max_confidence_points, 2)

    extra_regions = max(0, total_regions - 1)
    multiplicity_points = round(
        min(config.max_multiplicity_points, extra_regions * config.multiplicity_step), 2
    )

    density_norm = min(
        1.0, max(0.0, float(total_damage_area_ratio)) / config.density_saturation_ratio
    )
    density_points = round(density_norm * config.max_density_points, 2)

    raw_score = base_risk + area_points + confidence_points + multiplicity_points + density_points
    total_score = round(max(0.0, min(100.0, raw_score)), 1)
    category = classify_severity_level(total_score, config)

    factors = [
        {
            "factor": "Damage Type Risk",
            "contribution": round(base_risk, 1),
            "description": f"{damage_label} ({damage_class}) carries a baseline structural risk weight of {base_risk:.0f} pts.",
        },
        {
            "factor": "Relative Damage Area",
            "contribution": round(area_points, 1),
            "description": f"Bounding box covers {clamped_area * 100:.2f}% of the road image (+{area_points:.1f} pts).",
        },
        {
            "factor": "Detection Confidence",
            "contribution": round(confidence_points, 1),
            "description": f"Model confidence of {clamped_conf * 100:.1f}% contributes +{confidence_points:.1f} pts.",
        },
        {
            "factor": "Image Damage Density",
            "contribution": round(multiplicity_points + density_points, 1),
            "description": (
                f"{total_regions} detected region(s) covering {total_damage_area_ratio * 100:.2f}% "
                f"total area contribute +{multiplicity_points + density_points:.1f} pts."
            ),
        },
    ]

    explanation = (
        f"Preliminary AI-assisted severity score {total_score}/100 ({category}): "
        f"{damage_label} base weight ({base_risk:.0f}) + area ({area_points:.1f}) + "
        f"confidence ({confidence_points:.1f}) + image density ({multiplicity_points + density_points:.1f}). "
        "Heuristic surface estimate only; does not measure physical depth or pavement strength."
    )

    return total_score, category, factors, explanation


def calculate_overall_severity(
    detection_scores: List[float],
    config: SeverityConfig = DEFAULT_SEVERITY_CONFIG,
) -> Tuple[float, str]:
    """Aggregate region-level severity scores into an inspection-level score and label."""
    if not detection_scores:
        return 0.0, "NONE"

    max_score = max(detection_scores)
    mean_score = sum(detection_scores) / len(detection_scores)
    multi_bonus = min(6.0, max(0, len(detection_scores) - 1) * 1.5)
    overall = round(min(100.0, (0.70 * max_score) + (0.30 * mean_score) + multi_bonus), 1)
    return overall, classify_severity_level(overall, config)


def parse_severity_factors(explanation_json_or_text: str) -> List[Dict[str, object]]:
    """Safely parse stored severity factors if serialized as JSON."""
    if not explanation_json_or_text:
        return []
    try:
        parsed = json.loads(explanation_json_or_text)
        if isinstance(parsed, dict) and isinstance(parsed.get("factors"), list):
            return parsed["factors"]
    except (ValueError, TypeError):
        pass
    return []
