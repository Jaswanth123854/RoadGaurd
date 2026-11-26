from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class BoundingBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float


class SeverityFactor(BaseModel):
    factor: str
    contribution: float
    description: str


class ScoreFactor(BaseModel):
    factor: str
    value: float
    description: str


class DetectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    inspection_id: str
    damage_class: str
    damage_name: str
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    bbox_area_ratio: float
    severity_score: float
    severity_category: str
    severity_explanation: str
    recommendation: str
    severity_factors: List[SeverityFactor] = Field(default_factory=list)
    classification_rationale: str = ""


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    original_image_path: str
    annotated_image_path: str
    explanation_image_path: Optional[str] = None
    explanation_method: str = "NONE"
    original_image_url: str = ""
    annotated_image_url: str = ""
    explanation_image_url: Optional[str] = None
    image_width: int
    image_height: int
    created_at: datetime
    total_detections: int
    overall_severity_score: float
    overall_severity: str
    condition_score: float = 100.0
    condition_category: str = "GOOD"
    condition_explanation: str = ""
    condition_factors: List[ScoreFactor] = Field(default_factory=list)
    priority_score: float = 0.0
    priority_level: str = "LOW"
    priority_explanation: str = ""
    priority_factors: List[ScoreFactor] = Field(default_factory=list)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_label: Optional[str] = None
    location_source: Optional[str] = None
    road_segment_id: Optional[str] = None
    road_segment_name: Optional[str] = None
    maintenance_status: str = "OPEN"
    inference_mode: str
    model_name: str
    processing_time_ms: float
    summary: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    detections: List[DetectionOut] = Field(default_factory=list)
    disclaimer: str = (
        "AI-assisted preliminary estimate only. Severity scores, estimated Road Condition Index, "
        "priority rankings, and maintenance recommendations do not replace physical pavement testing "
        "or certified engineering inspection."
    )


class InspectionSummaryItem(BaseModel):
    id: str
    filename: str
    original_image_url: str
    annotated_image_url: str
    explanation_image_url: Optional[str] = None
    created_at: datetime
    total_detections: int
    overall_severity_score: float
    overall_severity: str
    condition_score: float = 100.0
    condition_category: str = "GOOD"
    priority_score: float = 0.0
    priority_level: str = "LOW"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_label: Optional[str] = None
    road_segment_id: Optional[str] = None
    road_segment_name: Optional[str] = None
    maintenance_status: str = "OPEN"
    inference_mode: str
    damage_classes: List[str]
    damage_names: List[str]
    summary: str


class InspectionListResponse(BaseModel):
    total: int
    items: List[InspectionSummaryItem]


class InspectionLocationUpdate(BaseModel):
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    location_label: Optional[str] = Field(default=None, max_length=255)
    location_source: Optional[str] = Field(default=None, max_length=32)
    road_segment_id: Optional[str] = None
    maintenance_status: Optional[str] = None


class BatchDetectionError(BaseModel):
    filename: str
    error: str


class BatchDetectionResponse(BaseModel):
    processed_count: int
    failed_count: int
    inspections: List[InspectionOut]
    errors: List[BatchDetectionError] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    model_loaded: bool
    inference_mode: str
    model_name: str
    weights_path: str
    weights_found: bool
    demo_fallback_enabled: bool
    confidence_threshold: float
    supported_classes: List[Dict[str, Any]]
    database_connected: bool


class CategoryCount(BaseModel):
    damage_class: str
    damage_name: str
    count: int
    avg_confidence: float
    avg_severity: float
    color: str


class SeverityDistributionItem(BaseModel):
    severity: str
    count: int
    percentage: float
    color: str


class TimelineItem(BaseModel):
    date: str
    inspections: int
    detections: int
    high_severity: int


class MapMarkerItem(BaseModel):
    id: str
    filename: str
    latitude: float
    longitude: float
    location_label: Optional[str] = None
    location_source: Optional[str] = None
    created_at: datetime
    total_detections: int
    overall_severity_score: float
    overall_severity: str
    condition_score: float
    condition_category: str
    priority_level: str
    priority_score: float
    damage_classes: List[str]
    damage_names: List[str]
    original_image_url: str
    annotated_image_url: str
    road_segment_id: Optional[str] = None
    road_segment_name: Optional[str] = None


class MapDataResponse(BaseModel):
    total_geotagged: int
    total_without_gps: int
    markers: List[MapMarkerItem]


class RoadSegmentCreate(BaseModel):
    segment_code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    road_category: str = Field(default="National Highway", max_length=64)
    road_importance: str = Field(default="STANDARD", pattern="^(CRITICAL|HIGH|STANDARD|LOW)$")
    traffic_volume_aadt: Optional[int] = Field(default=None, ge=0, le=500000)
    traffic_level: str = Field(default="UNSPECIFIED", pattern="^(UNSPECIFIED|LOW|MODERATE|HIGH|VERY_HIGH)$")
    traffic_weight: float = Field(default=1.0, ge=0.5, le=2.0)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    length_km: Optional[float] = Field(default=None, ge=0.01, le=5000.0)
    notes: str = Field(default="", max_length=2000)


class RoadSegmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    road_category: Optional[str] = Field(default=None, max_length=64)
    road_importance: Optional[str] = Field(default=None, pattern="^(CRITICAL|HIGH|STANDARD|LOW)$")
    traffic_volume_aadt: Optional[int] = Field(default=None, ge=0, le=500000)
    traffic_level: Optional[str] = Field(default=None, pattern="^(UNSPECIFIED|LOW|MODERATE|HIGH|VERY_HIGH)$")
    traffic_weight: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    length_km: Optional[float] = Field(default=None, ge=0.01, le=5000.0)
    notes: Optional[str] = Field(default=None, max_length=2000)


class RoadSegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    segment_code: str
    name: str
    road_category: str
    road_importance: str
    traffic_volume_aadt: Optional[int] = None
    traffic_level: str
    traffic_weight: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    length_km: Optional[float] = None
    notes: str
    created_at: datetime
    updated_at: datetime
    inspection_count: int = 0
    latest_condition_score: Optional[float] = None
    latest_condition_category: Optional[str] = None
    latest_priority_score: float = 0.0
    latest_priority_level: str = "LOW"
    open_tasks_count: int = 0
    completed_tasks_count: int = 0


class SegmentComparisonOut(BaseModel):
    has_comparison: bool
    note: str
    previous_inspection: Optional[InspectionSummaryItem] = None
    current_inspection: Optional[InspectionSummaryItem] = None
    detection_delta: int = 0
    severity_delta: float = 0.0
    condition_score_delta: float = 0.0
    damage_class_deltas: Dict[str, int] = Field(default_factory=dict)


class MaintenanceTaskCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(default="", max_length=2000)
    inspection_id: Optional[str] = None
    video_inspection_id: Optional[str] = None
    road_segment_id: Optional[str] = None
    assigned_to: str = Field(default="Unassigned", max_length=128)
    priority: str = Field(default="MEDIUM", pattern="^(CRITICAL|HIGH|MEDIUM|LOW)$")
    status: str = Field(default="Pending", pattern="^(Pending|In Progress|Completed)$")
    target_date: Optional[datetime] = None
    notes: str = Field(default="", max_length=2000)


class MaintenanceTaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    assigned_to: Optional[str] = Field(default=None, max_length=128)
    priority: Optional[str] = Field(default=None, pattern="^(CRITICAL|HIGH|MEDIUM|LOW)$")
    status: Optional[str] = Field(default=None, pattern="^(Pending|In Progress|Completed)$")
    target_date: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class MaintenanceTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    inspection_id: Optional[str] = None
    video_inspection_id: Optional[str] = None
    road_segment_id: Optional[str] = None
    road_segment_name: Optional[str] = None
    assigned_to: str
    priority: str
    status: str
    target_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    notes: str
    before_image_url: Optional[str] = None
    after_image_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class RoadSegmentDetailOut(BaseModel):
    segment: RoadSegmentOut
    inspections: List[InspectionSummaryItem]
    tasks: List[MaintenanceTaskOut]
    comparison: SegmentComparisonOut
    condition_timeline: List[Dict[str, Any]]


class PriorityRankItem(BaseModel):
    rank: int
    entity_type: str  # "SEGMENT" or "INSPECTION"
    entity_id: str
    label: str
    sub_label: str
    priority_score: float
    priority_level: str
    condition_score: float
    condition_category: str
    total_detections: int
    overall_severity: str
    traffic_level: str
    traffic_volume_aadt: Optional[int] = None
    road_importance: str
    explanation: str
    traffic_impact_note: str
    link_path: str


class PriorityRankingResponse(BaseModel):
    total: int
    weights_used: Dict[str, float]
    items: List[PriorityRankItem]


class VideoFrameOut(BaseModel):
    id: int
    frame_index: int
    timestamp_seconds: float
    annotated_frame_url: str
    detections_count: int
    max_severity_score: float
    severity_category: str
    detections: List[Dict[str, Any]]


class VideoInspectionOut(BaseModel):
    id: str
    filename: str
    annotated_video_url: Optional[str] = None
    road_segment_id: Optional[str] = None
    road_segment_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_label: Optional[str] = None
    duration_seconds: float
    fps: float
    total_video_frames: int
    frame_interval_seconds: float
    analyzed_frames_count: int
    total_detections: int
    high_severity_count: int
    medium_severity_count: int
    low_severity_count: int
    overall_severity_score: float
    overall_severity: str
    condition_score: float
    condition_category: str
    priority_score: float
    priority_level: str
    inference_mode: str
    model_name: str
    processing_time_ms: float
    summary: str
    category_counts: Dict[str, int] = Field(default_factory=dict)
    created_at: datetime
    frames: List[VideoFrameOut] = Field(default_factory=list)


class VideoInspectionSummary(BaseModel):
    id: str
    filename: str
    duration_seconds: float
    analyzed_frames_count: int
    total_detections: int
    overall_severity: str
    overall_severity_score: float
    condition_score: float
    condition_category: str
    priority_level: str
    inference_mode: str
    created_at: datetime


class AssistantQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


class AssistantReference(BaseModel):
    type: str
    id: str
    label: str
    link: str


class AssistantQueryResponse(BaseModel):
    question: str
    intent: str
    answer: str
    data_used: Dict[str, Any] = Field(default_factory=dict)
    references: List[AssistantReference] = Field(default_factory=list)
    disclaimer: str = (
        "Responses are generated strictly from stored RoadGuard AI database records using "
        "structured query logic without external LLM fabrication."
    )


class AnalyticsResponse(BaseModel):
    total_inspections: int
    total_detections: int
    avg_detections_per_inspection: float
    high_severity_count: int
    medium_severity_count: int
    low_severity_count: int
    no_damage_inspections: int
    high_severity_percentage: float
    most_frequent_damage: Optional[str] = None
    most_frequent_damage_class: Optional[str] = None
    avg_severity_score: float
    avg_condition_score: float = 100.0
    total_segments: int = 0
    geotagged_inspections: int = 0
    total_video_inspections: int = 0
    pending_tasks_count: int = 0
    in_progress_tasks_count: int = 0
    completed_tasks_count: int = 0
    critical_priority_count: int = 0
    high_priority_count: int = 0
    category_distribution: List[CategoryCount]
    severity_distribution: List[SeverityDistributionItem]
    inspections_over_time: List[TimelineItem]
    recent_inspections: List[InspectionSummaryItem]
