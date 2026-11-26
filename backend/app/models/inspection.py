from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RoadSegment(Base):
    """Represents a monitored highway or arterial road segment."""

    __tablename__ = "road_segments"

    id = Column(String(36), primary_key=True, index=True)
    segment_code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    road_category = Column(String(64), default="National Highway", nullable=False)
    road_importance = Column(String(32), default="STANDARD", nullable=False)
    traffic_volume_aadt = Column(Integer, nullable=True)
    traffic_level = Column(String(32), default="UNSPECIFIED", nullable=False)
    traffic_weight = Column(Float, default=1.0, nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    length_km = Column(Float, nullable=True)
    notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    inspections = relationship(
        "Inspection",
        back_populates="road_segment",
        order_by="Inspection.created_at.desc()",
    )
    video_inspections = relationship(
        "VideoInspection",
        back_populates="road_segment",
        order_by="VideoInspection.created_at.desc()",
    )
    maintenance_tasks = relationship(
        "MaintenanceTask",
        back_populates="road_segment",
        order_by="MaintenanceTask.created_at.desc()",
    )


class Inspection(Base):
    """Represents a single road surface image inspection event."""

    __tablename__ = "inspections"

    id = Column(String(36), primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    original_image_path = Column(String(500), nullable=False)
    annotated_image_path = Column(String(500), nullable=False)
    explanation_image_path = Column(String(500), nullable=True)
    explanation_method = Column(String(64), default="NONE", nullable=False)
    image_width = Column(Integer, nullable=False)
    image_height = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    total_detections = Column(Integer, default=0, nullable=False)
    overall_severity_score = Column(Float, default=0.0, nullable=False)
    overall_severity = Column(String(16), default="NONE", nullable=False, index=True)
    condition_score = Column(Float, default=100.0, nullable=False)
    condition_category = Column(String(32), default="GOOD", nullable=False)
    condition_explanation = Column(Text, default="", nullable=False)
    priority_score = Column(Float, default=0.0, nullable=False)
    priority_level = Column(String(16), default="LOW", nullable=False, index=True)
    priority_explanation = Column(Text, default="", nullable=False)
    latitude = Column(Float, nullable=True, index=True)
    longitude = Column(Float, nullable=True, index=True)
    location_label = Column(String(255), nullable=True)
    location_source = Column(String(32), nullable=True)
    road_segment_id = Column(
        String(36),
        ForeignKey("road_segments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    maintenance_status = Column(String(32), default="OPEN", nullable=False)
    inference_mode = Column(String(32), default="DEMO_MODE", nullable=False)
    model_name = Column(String(128), default="YOLOv8-RDD", nullable=False)
    processing_time_ms = Column(Float, default=0.0, nullable=False)
    summary = Column(Text, default="", nullable=False)
    metadata_json = Column(Text, default="{}", nullable=False)

    road_segment = relationship("RoadSegment", back_populates="inspections")
    detections = relationship(
        "Detection",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="Detection.severity_score.desc()",
    )
    maintenance_tasks = relationship(
        "MaintenanceTask",
        back_populates="inspection",
        order_by="MaintenanceTask.created_at.desc()",
    )


class Detection(Base):
    """Represents an individual detected road damage region inside an inspection."""

    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    inspection_id = Column(
        String(36),
        ForeignKey("inspections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    damage_class = Column(String(16), nullable=False, index=True)
    damage_name = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=False)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    bbox_area_ratio = Column(Float, nullable=False)
    severity_score = Column(Float, nullable=False)
    severity_category = Column(String(16), nullable=False, index=True)
    severity_explanation = Column(Text, default="", nullable=False)
    recommendation = Column(Text, default="", nullable=False)

    inspection = relationship("Inspection", back_populates="detections")


class VideoInspection(Base):
    """Represents a video-based road inspection session."""

    __tablename__ = "video_inspections"

    id = Column(String(36), primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    video_path = Column(String(500), nullable=False)
    annotated_video_path = Column(String(500), nullable=True)
    road_segment_id = Column(
        String(36),
        ForeignKey("road_segments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_label = Column(String(255), nullable=True)
    duration_seconds = Column(Float, default=0.0, nullable=False)
    fps = Column(Float, default=0.0, nullable=False)
    total_video_frames = Column(Integer, default=0, nullable=False)
    frame_interval_seconds = Column(Float, default=1.0, nullable=False)
    analyzed_frames_count = Column(Integer, default=0, nullable=False)
    total_detections = Column(Integer, default=0, nullable=False)
    high_severity_count = Column(Integer, default=0, nullable=False)
    medium_severity_count = Column(Integer, default=0, nullable=False)
    low_severity_count = Column(Integer, default=0, nullable=False)
    overall_severity_score = Column(Float, default=0.0, nullable=False)
    overall_severity = Column(String(16), default="NONE", nullable=False)
    condition_score = Column(Float, default=100.0, nullable=False)
    condition_category = Column(String(32), default="GOOD", nullable=False)
    priority_score = Column(Float, default=0.0, nullable=False)
    priority_level = Column(String(16), default="LOW", nullable=False)
    inference_mode = Column(String(32), default="DEMO_MODE", nullable=False)
    model_name = Column(String(128), default="YOLOv8-RDD", nullable=False)
    processing_time_ms = Column(Float, default=0.0, nullable=False)
    summary = Column(Text, default="", nullable=False)
    metadata_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    road_segment = relationship("RoadSegment", back_populates="video_inspections")
    frames = relationship(
        "VideoFrameDetection",
        back_populates="video_inspection",
        cascade="all, delete-orphan",
        order_by="VideoFrameDetection.frame_index.asc()",
    )


class VideoFrameDetection(Base):
    """Represents sampled frame analysis within a video inspection."""

    __tablename__ = "video_frame_detections"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    video_inspection_id = Column(
        String(36),
        ForeignKey("video_inspections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    frame_index = Column(Integer, nullable=False)
    timestamp_seconds = Column(Float, nullable=False)
    annotated_frame_path = Column(String(500), nullable=False)
    detections_count = Column(Integer, default=0, nullable=False)
    max_severity_score = Column(Float, default=0.0, nullable=False)
    severity_category = Column(String(16), default="NONE", nullable=False)
    detections_json = Column(Text, default="[]", nullable=False)

    video_inspection = relationship("VideoInspection", back_populates="frames")


class MaintenanceTask(Base):
    """Represents a highway repair or maintenance work order."""

    __tablename__ = "maintenance_tasks"

    id = Column(String(36), primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, default="", nullable=False)
    inspection_id = Column(
        String(36),
        ForeignKey("inspections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    video_inspection_id = Column(
        String(36),
        ForeignKey("video_inspections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    road_segment_id = Column(
        String(36),
        ForeignKey("road_segments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_to = Column(String(128), default="Unassigned", nullable=False)
    priority = Column(String(16), default="MEDIUM", nullable=False, index=True)
    status = Column(String(32), default="Pending", nullable=False, index=True)
    target_date = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, default="", nullable=False)
    before_image_path = Column(String(500), nullable=True)
    after_image_path = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    inspection = relationship("Inspection", back_populates="maintenance_tasks")
    road_segment = relationship("RoadSegment", back_populates="maintenance_tasks")
