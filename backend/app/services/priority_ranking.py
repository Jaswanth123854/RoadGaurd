from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

DAMAGE_URGENCY_POINTS: Dict[str, float] = {
    "D40": 100.0,  # Potholes create immediate wheel/safety hazards
    "D20": 80.0,   # Alligator cracks indicate fatigue / base distress
    "D10": 55.0,
    "D00": 45.0,
}

IMPORTANCE_SCORES: Dict[str, float] = {
    "CRITICAL": 100.0,
    "HIGH": 78.0,
    "STANDARD": 50.0,
    "LOW": 25.0,
}

TRAFFIC_LEVEL_SCORES: Dict[str, float] = {
    "VERY_HIGH": 100.0,
    "HIGH": 80.0,
    "MODERATE": 55.0,
    "LOW": 30.0,
    "UNSPECIFIED": 50.0,
}


@dataclass
class PriorityWeights:
    """Configurable weights for intelligent repair priority scoring (sum = 1.0)."""

    severity: float = 0.38
    detection_count: float = 0.14
    damage_density: float = 0.14
    damage_type: float = 0.14
    traffic_importance: float = 0.14
    inspection_age: float = 0.06

    def as_dict(self) -> Dict[str, float]:
        return {
            "severity": self.severity,
            "detection_count": self.detection_count,
            "damage_density": self.damage_density,
            "damage_type": self.damage_type,
            "traffic_importance": self.traffic_importance,
            "inspection_age": self.inspection_age,
        }


DEFAULT_PRIORITY_WEIGHTS = PriorityWeights()


def classify_priority_level(score: float) -> str:
    if score >= 75.0:
        return "CRITICAL"
    if score >= 50.0:
        return "HIGH"
    if score >= 25.0:
        return "MEDIUM"
    return "LOW"


def calculate_repair_priority(
    overall_severity_score: float,
    total_detections: int,
    total_damage_area_ratio: float,
    damage_classes: List[str],
    created_at: Optional[datetime] = None,
    traffic_volume_aadt: Optional[int] = None,
    traffic_level: str = "UNSPECIFIED",
    road_importance: str = "STANDARD",
    traffic_weight: float = 1.0,
    weights: PriorityWeights = DEFAULT_PRIORITY_WEIGHTS,
) -> Tuple[float, str, List[Dict[str, Any]], str, str]:
    """
    Calculate an explainable maintenance priority score in [0, 100] (higher = more urgent).
    Uses manually supplied traffic / road importance when provided; never fabricates traffic data.
    """
    if total_detections == 0 and overall_severity_score <= 0.0:
        factors = [
            {
                "factor": "Surface Damage Urgency",
                "value": 0.0,
                "description": "No road damage detections recorded.",
            }
        ]
        return (
            0.0,
            "LOW",
            factors,
            "Priority Score 0.0/100 (LOW): No road surface damage detected.",
            "Traffic multiplier not applied because zero defects were detected.",
        )

    sev_component = max(0.0, min(100.0, float(overall_severity_score)))
    count_component = min(100.0, (float(total_detections) / 6.0) * 100.0)
    density_component = min(100.0, (max(0.0, float(total_damage_area_ratio)) / 0.20) * 100.0)

    if damage_classes:
        type_component = max(
            DAMAGE_URGENCY_POINTS.get(str(c).upper(), 50.0) for c in damage_classes
        )
    else:
        type_component = 40.0

    # Age factor: older unresolved inspections gain modest urgency (+0 to +100 over 60 days)
    age_days = 0.0
    if created_at is not None:
        now = datetime.now(timezone.utc)
        ref = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (now - ref).total_seconds() / 86400.0)
    age_component = min(100.0, (age_days / 60.0) * 100.0)

    # Traffic & road importance (strictly from manual inputs)
    imp_score = IMPORTANCE_SCORES.get((road_importance or "STANDARD").upper(), 50.0)
    if traffic_volume_aadt is not None and traffic_volume_aadt >= 0:
        # 50,000+ AADT saturates traffic component
        traf_score = min(100.0, (float(traffic_volume_aadt) / 50000.0) * 100.0)
        traffic_desc = f"Manual AADT {traffic_volume_aadt:,} veh/day"
        has_manual_traffic = True
    elif traffic_level and traffic_level.upper() != "UNSPECIFIED":
        traf_score = TRAFFIC_LEVEL_SCORES.get(traffic_level.upper(), 50.0)
        traffic_desc = f"Manual traffic level '{traffic_level.upper()}'"
        has_manual_traffic = True
    else:
        traf_score = 50.0
        traffic_desc = "No manual traffic input (neutral baseline)"
        has_manual_traffic = False

    combined_traffic_imp = (0.55 * traf_score) + (0.45 * imp_score)

    base_score = (
        weights.severity * sev_component
        + weights.detection_count * count_component
        + weights.damage_density * density_component
        + weights.damage_type * type_component
        + weights.traffic_importance * combined_traffic_imp
        + weights.inspection_age * age_component
    )

    clamped_mult = max(0.5, min(2.0, float(traffic_weight or 1.0)))
    final_score = round(max(0.0, min(100.0, base_score * clamped_mult)), 1)
    level = classify_priority_level(final_score)

    traffic_impact_delta = round(final_score - base_score, 1)
    if has_manual_traffic or clamped_mult != 1.0 or (road_importance or "STANDARD").upper() != "STANDARD":
        traffic_impact_note = (
            f"{traffic_desc}, importance '{(road_importance or 'STANDARD').upper()}', "
            f"traffic weight {clamped_mult:.2f}x (impact {traffic_impact_delta:+.1f} pts vs unweighted base)."
        )
    else:
        traffic_impact_note = (
            "Traffic data not provided; neutral baseline (1.00x) and STANDARD road importance applied."
        )

    factors = [
        {
            "factor": "Severity Score",
            "value": round(weights.severity * sev_component, 1),
            "description": f"Overall severity {sev_component:.1f}/100 × {weights.severity:.2f} weight.",
        },
        {
            "factor": "Defect Count & Density",
            "value": round(
                weights.detection_count * count_component + weights.damage_density * density_component,
                1,
            ),
            "description": (
                f"{total_detections} region(s) covering {total_damage_area_ratio * 100:.2f}% area."
            ),
        },
        {
            "factor": "Damage Type Urgency",
            "value": round(weights.damage_type * type_component, 1),
            "description": f"Highest-risk class score {type_component:.0f}/100 × {weights.damage_type:.2f} weight.",
        },
        {
            "factor": "Traffic & Road Importance",
            "value": round(weights.traffic_importance * combined_traffic_imp, 1),
            "description": traffic_impact_note,
        },
        {
            "factor": "Inspection Age",
            "value": round(weights.inspection_age * age_component, 1),
            "description": f"Unresolved age {age_days:.1f} day(s).",
        },
    ]

    explanation = (
        f"Repair Priority {final_score}/100 ({level}): weighted combination of damage severity "
        f"({sev_component:.1f}), defect count ({total_detections}), area density "
        f"({total_damage_area_ratio * 100:.2f}%), worst damage class urgency ({type_component:.0f}), "
        f"and traffic/importance ({traffic_impact_note})."
    )

    return final_score, level, factors, explanation, traffic_impact_note
