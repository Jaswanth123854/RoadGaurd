from typing import Dict

RECOMMENDATION_MATRIX: Dict[str, Dict[str, str]] = {
    "D00": {
        "LOW": (
            "Monitor and consider preventive crack sealing to prevent water infiltration "
            "into the sub-base."
        ),
        "MEDIUM": (
            "Schedule crack sealing and inspect the affected pavement section for "
            "edge spalling or longitudinal extension."
        ),
        "HIGH": (
            "Prioritize detailed pavement inspection and appropriate repair such as "
            "routing and sealing or partial-depth patching."
        ),
    },
    "D10": {
        "LOW": (
            "Monitor and seal if appropriate during routine preventive maintenance cycles."
        ),
        "MEDIUM": (
            "Schedule crack sealing and inspect progression across adjacent lane joints."
        ),
        "HIGH": (
            "Prioritize detailed inspection and repair planning to prevent joint "
            "deterioration and ride roughness."
        ),
    },
    "D20": {
        "LOW": (
            "Monitor the affected area and assess progression of interconnected fatigue cracking."
        ),
        "MEDIUM": (
            "Schedule pavement condition assessment to evaluate moisture ingress and "
            "localized base support."
        ),
        "HIGH": (
            "Prioritize structural assessment and potential rehabilitation such as "
            "full-depth patching or overlay."
        ),
    },
    "D40": {
        "LOW": (
            "Monitor and plan localized repair before traffic loading and moisture expand the depression."
        ),
        "MEDIUM": (
            "Schedule patching and inspect the surrounding pavement for secondary cracking "
            "or drainage issues."
        ),
        "HIGH": (
            "Prioritize repair and conduct a detailed site inspection promptly to mitigate "
            "road-user safety hazards."
        ),
    },
}

DEFAULT_RECOMMENDATIONS: Dict[str, str] = {
    "LOW": "Monitor the surface anomaly during routine highway patrols.",
    "MEDIUM": "Schedule a field inspection and preventive surface maintenance.",
    "HIGH": "Prioritize detailed engineering inspection and corrective pavement repair.",
}

RECOMMENDATION_DISCLAIMER = (
    "Preliminary AI-assisted recommendation only; verify field conditions and repair "
    "specifications with qualified road maintenance engineers."
)


def get_maintenance_recommendation(damage_class: str, severity_category: str) -> str:
    """Generate a dynamic maintenance recommendation from damage class and severity."""
    level = severity_category.upper()
    class_map = RECOMMENDATION_MATRIX.get(damage_class.upper(), DEFAULT_RECOMMENDATIONS)
    base_action = class_map.get(level, DEFAULT_RECOMMENDATIONS.get(level, DEFAULT_RECOMMENDATIONS["LOW"]))
    return f"{base_action} ({RECOMMENDATION_DISCLAIMER})"
