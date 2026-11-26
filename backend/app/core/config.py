from pathlib import Path
from typing import Dict, List, TypedDict
from pydantic_settings import BaseSettings, SettingsConfigDict


class DamageClassMeta(TypedDict):
    code: str
    name: str
    short_label: str
    description: str
    color_bgr: tuple[int, int, int]
    color_hex: str
    base_risk_weight: float


# Extensible road damage taxonomy based on the Road Damage Dataset (RDD2022)
DAMAGE_CLASSES: Dict[str, DamageClassMeta] = {
    "D00": {
        "code": "D00",
        "name": "Longitudinal Cracks",
        "short_label": "Longitudinal",
        "description": "Linear cracks running parallel to the pavement centerline or traffic direction.",
        "color_bgr": (255, 165, 0),
        "color_hex": "#3B82F6",
        "base_risk_weight": 18.0,
    },
    "D10": {
        "code": "D10",
        "name": "Transverse Cracks",
        "short_label": "Transverse",
        "description": "Linear cracks running perpendicular to the pavement centerline.",
        "color_bgr": (235, 196, 20),
        "color_hex": "#06B6D4",
        "base_risk_weight": 20.0,
    },
    "D20": {
        "code": "D20",
        "name": "Alligator Cracks",
        "short_label": "Alligator",
        "description": "Interconnected fatigue cracking forming a polygon pattern resembling alligator skin.",
        "color_bgr": (0, 140, 255),
        "color_hex": "#F97316",
        "base_risk_weight": 28.0,
    },
    "D40": {
        "code": "D40",
        "name": "Potholes",
        "short_label": "Pothole",
        "description": "Bowl-shaped depressions in the pavement surface caused by structural failure.",
        "color_bgr": (68, 68, 239),
        "color_hex": "#EF4444",
        "base_risk_weight": 35.0,
    },
}

YOLO_CLASS_ALIAS_MAP: Dict[str | int, str] = {
    0: "D00",
    1: "D10",
    2: "D20",
    3: "D40",
    "0": "D00",
    "1": "D10",
    "2": "D20",
    "3": "D40",
    "D00": "D00",
    "D10": "D10",
    "D20": "D20",
    "D40": "D40",
    "longitudinal": "D00",
    "longitudinal crack": "D00",
    "longitudinal_crack": "D00",
    "transverse": "D10",
    "transverse crack": "D10",
    "transverse_crack": "D10",
    "alligator": "D20",
    "alligator crack": "D20",
    "alligator_crack": "D20",
    "pothole": "D40",
    "potholes": "D40",
}

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "RoadGuard AI"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'storage' / 'roadguard.db').as_posix()}"

    UPLOAD_DIR: str = str(BASE_DIR / "storage" / "uploads")
    ANNOTATED_DIR: str = str(BASE_DIR / "storage" / "annotated")
    REPORTS_DIR: str = str(BASE_DIR / "storage" / "reports")
    VIDEO_DIR: str = str(BASE_DIR / "storage" / "videos")
    WEIGHTS_DIR: str = str(BASE_DIR / "weights")

    MAX_UPLOAD_SIZE_MB: int = 10
    MAX_VIDEO_SIZE_MB: int = 100
    MIN_IMAGE_WIDTH: int = 64
    MIN_IMAGE_HEIGHT: int = 64
    MAX_IMAGE_WIDTH: int = 8192
    MAX_IMAGE_HEIGHT: int = 8192
    MAX_BATCH_FILES: int = 10
    DEFAULT_FRAME_INTERVAL_SEC: float = 1.0
    MAX_VIDEO_FRAMES_ANALYZED: int = 60

    MODEL_WEIGHTS_PATH: str = str(BASE_DIR / "weights" / "rdd_yolov8.pt")
    MODEL_CONFIDENCE_THRESHOLD: float = 0.25
    MODEL_IOU_THRESHOLD: float = 0.45
    MODEL_IMAGE_SIZE: int = 640
    ENABLE_DEMO_FALLBACK: bool = True

    def resolve_path(self, path_str: str) -> Path:
        p = Path(path_str)
        if not p.is_absolute():
            return (BASE_DIR / p).resolve()
        return p.resolve()

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        return self.resolve_path(self.UPLOAD_DIR)

    @property
    def annotated_path(self) -> Path:
        return self.resolve_path(self.ANNOTATED_DIR)

    @property
    def reports_path(self) -> Path:
        return self.resolve_path(self.REPORTS_DIR)

    @property
    def video_path(self) -> Path:
        return self.resolve_path(self.VIDEO_DIR)

    @property
    def weights_path(self) -> Path:
        return self.resolve_path(self.MODEL_WEIGHTS_PATH)

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def max_video_bytes(self) -> int:
        return self.MAX_VIDEO_SIZE_MB * 1024 * 1024


settings = Settings()
