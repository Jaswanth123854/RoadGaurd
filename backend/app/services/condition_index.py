from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from app.core.config import DAMAGE_CLASSES

# Class impact multipliers for Estimated AI Road Condition Index (higher = steeper deduction)
DAMAGE_CONDITION_MULTIPLIERS: Dict[str, float] = {
    "D00": 0.85,  # Longitudinal cracks
    "D10": 0.90,  # Transverse cracks
    "D20": 1.25,  # Alligator fatigue cracking
    "D40": 1.45,  # Potholes
}


@dataclass
class ConditionIndexConfig:
    """
    Configurable scoring parameters for the Estimated AI-Based Road Condition Index.
    Scale definition: 100 = No surface distress detected (optimal), 0 = Severe deterioration.
    """

    max_score: float = 100.0
    severity_deduction_weight: float = 0.45
    density_deduction_max: float = 28.0
    density_saturation_ratio: float = 0.25
    count_deduction_step: float = 4.0
    count_deduction_max: float = 20.0
    good_threshold: float = 80.0
    fair_threshold: float = 60.0
    poor_threshold: float = 40.0


DEFAULT_CONDITION_CONFIG = ConditionIndexConfig()


def classify_condition_category(
    score: float, config: ConditionIndexConfig = DEFAULT_CONDITION_CONFIG
) -> str:
    if score >= config.good_threshold:
        return "GOOD"
    if score >= config.fair_threshold:
        return "FAIR"
    if score >= config.poor_threshold:
        return "POOR"
    return "CRITICAL"


def calculate_road_condition_index(
    detections: List[Dict[str, Any]],
    config: ConditionIndexConfig = DEFAULT_CONDITION_CONFIG,
) -> Tuple[float, str, List[Dict[str, Any]], str]:
    """
    Compute an estimated AI-based Road Condition Score between 0 and 100.
    Higher score indicates better estimated surface condition (100 = optimal, 0 = critical).
    """
    if not detections:
        factors = [
            {
                "factor": "Surface Distress Deduction",
                "value": 0.0,
                "description": "No road surface damage regions detected above threshold.",
            },
            {
                "factor": "Area Density Penalty",
                "value": 0.0,
                "description": "0.00% cumulative damaged image area.",
            },
            {
                "factor": "Multi-Defect Penalty",
                "value": 0.0,
                "description": "0 detected defect regions.",
            },
        ]
        explanation = (
            "Estimated AI-Based Road Condition Score: 100.0/100 (GOOD). "
            "Scale: higher = better condition (100 optimal, 0 severe). "
            "Note: AI-assisted surface estimate only; not an official engineering PCI."
        )
        return 100.0, "GOOD", factors, explanation

    weighted_severities = []
    total_area_ratio = 0.0
    for det in detections:
        cls_code = str(det.get("damage_class", "D00")).upper()
        mult = DAMAGE_CONDITION_MULTIPLIERS.get(cls_code, 1.0)
        sev_score = float(det.get("severity_score", 0.0))
        weighted_severities.append(sev_score * mult)
        total_area_ratio += float(det.get("bbox_area_ratio", 0.0))

    peak_weighted_sev = max(weighted_severities)
    avg_weighted_sev = sum(weighted_severities) / len(weighted_severities)
    composite_sev = (0.65 * peak_weighted_sev) + (0.35 * avg_weighted_sev)

    severity_penalty = round(min(55.0, composite_sev * config.severity_deduction_weight), 1)

    clamped_area = max(0.0, min(1.0, total_area_ratio))
    density_penalty = round(
        min(
            config.density_deduction_max,
            (clamped_area / config.density_saturation_ratio) ** 0.85 * config.density_deduction_max,
        ),
        1,
    )

    count_penalty = round(
        min(config.count_deduction_max, len(detections) * config.count_deduction_step),
        1,
    )

    raw_condition = config.max_score - (severity_penalty + density_penalty + count_penalty)
    score = round(max(0.0, min(100.0, raw_condition)), 1)
    category = classify_condition_category(score, config)

    present_names = sorted(
        {
            DAMAGE_CLASSES.get(str(d.get("damage_class", "")).upper(), {}).get(
                "short_label", str(d.get("damage_class", ""))
            )
            for d in detections
        }
    )

    factors = [
        {
            "factor": "Weighted Severity Deduction",
            "value": -severity_penalty,
            "description": (
                f"Deducts {severity_penalty} pts based on damage class multipliers "
                f"({', '.join(present_names)}) and region severity scores."
            ),
        },
        {
            "factor": "Area Density Deduction",
            "value": -density_penalty,
            "description": (
                f"Cumulative damaged bounding-box coverage of {clamped_area * 100:.2f}% "
                f"deducts {density_penalty} pts."
            ),
        },
        {
            "factor": "Defect Frequency Deduction",
            "value": -count_penalty,
            "description": f"{len(detections)} detected defect region(s) deduct {count_penalty} pts.",
        },
    ]

    explanation = (
        f"Estimated AI-Based Road Condition Score: {score}/100 ({category}). "
        f"Scale: higher = better condition (100 = undamaged, 0 = severe distress). "
        f"Computed from 100 - ({severity_penalty} severity + {density_penalty} density + "
        f"{count_penalty} frequency). Preliminary AI surface estimate only; not an official engineering PCI."
    )

    return score, category, factors, explanation
