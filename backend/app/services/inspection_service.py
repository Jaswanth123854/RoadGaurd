import json
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, joinedload

from app.core.config import DAMAGE_CLASSES, settings
from app.models.inspection import (
    Detection,
    Inspection,
    MaintenanceTask,
    RoadSegment,
    VideoInspection,
)
from app.schemas.inspection import (
    AnalyticsResponse,
    CategoryCount,
    DetectionOut,
    InspectionListResponse,
    InspectionLocationUpdate,
    InspectionOut,
    InspectionSummaryItem,
    MapDataResponse,
    MapMarkerItem,
    SeverityDistributionItem,
    TimelineItem,
)
from app.services.condition_index import calculate_road_condition_index
from app.services.explainability import (
    build_detection_rationale,
    generate_explanation_visualization,
)
from app.services.image_processing import draw_annotations, preprocess_for_inference, save_rgb_image
from app.services.model_service import ModelNotReadyError, get_model_service
from app.services.priority_ranking import calculate_repair_priority
from app.services.recommendations import get_maintenance_recommendation
from app.services.severity import (
    calculate_detection_severity,
    calculate_overall_severity,
    parse_severity_factors,
)
from app.utils.file_utils import validate_and_decode_image

SEVERITY_HEX_COLORS = {
    "HIGH": "#EF4444",
    "MEDIUM": "#F97316",
    "LOW": "#22C55E",
    "NONE": "#94A3B8",
}


def generate_inspection_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    short_uid = uuid.uuid4().hex[:6].upper()
    return f"RG-{stamp}-{short_uid}"


def build_image_url(filename: str) -> str:
    return f"/api/images/{filename}"


def _parse_json_factors(raw_text: str) -> List[Dict]:
    if not raw_text:
        return []
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict) and isinstance(parsed.get("factors"), list):
            return parsed["factors"]
    except (ValueError, TypeError):
        pass
    return []


def _extract_json_text(raw_text: str) -> str:
    if not raw_text:
        return ""
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict) and "text" in parsed:
            return str(parsed["text"])
    except (ValueError, TypeError):
        pass
    return raw_text


def inspection_to_schema(insp: Inspection) -> InspectionOut:
    try:
        metadata = json.loads(insp.metadata_json or "{}")
    except (ValueError, TypeError):
        metadata = {}

    detections_out: List[DetectionOut] = []
    for det in insp.detections:
        explanation_text = _extract_json_text(det.severity_explanation)
        factors = parse_severity_factors(det.severity_explanation)
        det_dict = {
            "damage_class": det.damage_class,
            "confidence": det.confidence,
            "bbox_x1": det.bbox_x1,
            "bbox_y1": det.bbox_y1,
            "bbox_x2": det.bbox_x2,
            "bbox_y2": det.bbox_y2,
            "bbox_area_ratio": det.bbox_area_ratio,
        }
        rationale = build_detection_rationale(det_dict, insp.image_width, insp.image_height)

        detections_out.append(
            DetectionOut(
                id=det.id,
                inspection_id=det.inspection_id,
                damage_class=det.damage_class,
                damage_name=det.damage_name,
                confidence=det.confidence,
                bbox_x1=det.bbox_x1,
                bbox_y1=det.bbox_y1,
                bbox_x2=det.bbox_x2,
                bbox_y2=det.bbox_y2,
                bbox_area_ratio=det.bbox_area_ratio,
                severity_score=det.severity_score,
                severity_category=det.severity_category,
                severity_explanation=explanation_text,
                recommendation=det.recommendation,
                severity_factors=factors,
                classification_rationale=rationale,
            )
        )

    return InspectionOut(
        id=insp.id,
        filename=insp.filename,
        original_image_path=insp.original_image_path,
        annotated_image_path=insp.annotated_image_path,
        explanation_image_path=insp.explanation_image_path,
        explanation_method=insp.explanation_method or "NONE",
        original_image_url=build_image_url(insp.original_image_path),
        annotated_image_url=build_image_url(insp.annotated_image_path),
        explanation_image_url=(
            build_image_url(insp.explanation_image_path) if insp.explanation_image_path else None
        ),
        image_width=insp.image_width,
        image_height=insp.image_height,
        created_at=insp.created_at,
        total_detections=insp.total_detections,
        overall_severity_score=insp.overall_severity_score,
        overall_severity=insp.overall_severity,
        condition_score=insp.condition_score,
        condition_category=insp.condition_category,
        condition_explanation=_extract_json_text(insp.condition_explanation),
        condition_factors=_parse_json_factors(insp.condition_explanation),
        priority_score=insp.priority_score,
        priority_level=insp.priority_level,
        priority_explanation=_extract_json_text(insp.priority_explanation),
        priority_factors=_parse_json_factors(insp.priority_explanation),
        latitude=insp.latitude,
        longitude=insp.longitude,
        location_label=insp.location_label,
        location_source=insp.location_source,
        road_segment_id=insp.road_segment_id,
        road_segment_name=insp.road_segment.name if insp.road_segment else None,
        maintenance_status=insp.maintenance_status or "OPEN",
        inference_mode=insp.inference_mode,
        model_name=insp.model_name,
        processing_time_ms=insp.processing_time_ms,
        summary=insp.summary,
        metadata=metadata,
        detections=detections_out,
    )


def inspection_to_summary(insp: Inspection) -> InspectionSummaryItem:
    unique_classes: List[str] = []
    unique_names: List[str] = []
    for det in insp.detections:
        if det.damage_class not in unique_classes:
            unique_classes.append(det.damage_class)
            unique_names.append(det.damage_name)

    return InspectionSummaryItem(
        id=insp.id,
        filename=insp.filename,
        original_image_url=build_image_url(insp.original_image_path),
        annotated_image_url=build_image_url(insp.annotated_image_path),
        explanation_image_url=(
            build_image_url(insp.explanation_image_path) if insp.explanation_image_path else None
        ),
        created_at=insp.created_at,
        total_detections=insp.total_detections,
        overall_severity_score=insp.overall_severity_score,
        overall_severity=insp.overall_severity,
        condition_score=insp.condition_score,
        condition_category=insp.condition_category,
        priority_score=insp.priority_score,
        priority_level=insp.priority_level,
        latitude=insp.latitude,
        longitude=insp.longitude,
        location_label=insp.location_label,
        road_segment_id=insp.road_segment_id,
        road_segment_name=insp.road_segment.name if insp.road_segment else None,
        maintenance_status=insp.maintenance_status or "OPEN",
        inference_mode=insp.inference_mode,
        damage_classes=unique_classes,
        damage_names=unique_names,
        summary=insp.summary,
    )


def run_and_save_inspection(
    db: Session,
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None = None,
    conf_threshold: Optional[float] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    location_label: Optional[str] = None,
    location_source: Optional[str] = None,
    road_segment_id: Optional[str] = None,
) -> InspectionOut:
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both latitude and longitude must be provided together.",
        )

    segment: Optional[RoadSegment] = None
    if road_segment_id:
        segment = db.query(RoadSegment).filter(RoadSegment.id == road_segment_id).first()
        if segment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Road segment '{road_segment_id}' was not found.",
            )

    rgb_image, _, width, height, safe_name = validate_and_decode_image(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )
    preprocessed = preprocess_for_inference(rgb_image)
    model_service = get_model_service()

    try:
        inference = model_service.predict(preprocessed, conf_threshold=conf_threshold)
    except ModelNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    inspection_id = generate_inspection_id()
    total_regions = len(inference.detections)
    total_damage_area_ratio = sum(d.bbox_area_ratio for d in inference.detections)

    detection_records: List[Detection] = []
    annotation_dicts: List[Dict] = []
    scores: List[float] = []

    for raw in inference.detections:
        sev_score, sev_cat, factors, explanation_text = calculate_detection_severity(
            damage_class=raw.damage_class,
            confidence=raw.confidence,
            bbox_area_ratio=raw.bbox_area_ratio,
            total_regions=total_regions,
            total_damage_area_ratio=total_damage_area_ratio,
        )
        recommendation = get_maintenance_recommendation(raw.damage_class, sev_cat)
        scores.append(sev_score)

        serialized_explanation = json.dumps({"text": explanation_text, "factors": factors})

        det_record = Detection(
            inspection_id=inspection_id,
            damage_class=raw.damage_class,
            damage_name=raw.damage_name,
            confidence=raw.confidence,
            bbox_x1=raw.bbox_x1,
            bbox_y1=raw.bbox_y1,
            bbox_x2=raw.bbox_x2,
            bbox_y2=raw.bbox_y2,
            bbox_area_ratio=raw.bbox_area_ratio,
            severity_score=sev_score,
            severity_category=sev_cat,
            severity_explanation=serialized_explanation,
            recommendation=recommendation,
        )
        detection_records.append(det_record)
        annotation_dicts.append(
            {
                "damage_class": raw.damage_class,
                "damage_name": raw.damage_name,
                "confidence": raw.confidence,
                "bbox_x1": raw.bbox_x1,
                "bbox_y1": raw.bbox_y1,
                "bbox_x2": raw.bbox_x2,
                "bbox_y2": raw.bbox_y2,
                "bbox_area_ratio": raw.bbox_area_ratio,
                "severity_score": sev_score,
                "severity_category": sev_cat,
            }
        )

    overall_score, overall_severity = calculate_overall_severity(scores)
    cond_score, cond_cat, cond_factors, cond_expl = calculate_road_condition_index(annotation_dicts)

    unique_classes = sorted({d["damage_class"] for d in annotation_dicts})
    prio_score, prio_level, prio_factors, prio_expl, traffic_note = calculate_repair_priority(
        overall_severity_score=overall_score,
        total_detections=total_regions,
        total_damage_area_ratio=total_damage_area_ratio,
        damage_classes=unique_classes,
        traffic_volume_aadt=segment.traffic_volume_aadt if segment else None,
        traffic_level=segment.traffic_level if segment else "UNSPECIFIED",
        road_importance=segment.road_importance if segment else "STANDARD",
        traffic_weight=segment.traffic_weight if segment else 1.0,
    )

    annotated_rgb = draw_annotations(preprocessed, annotation_dicts, inference.inference_mode)
    xai_rgb, xai_method, xai_note = generate_explanation_visualization(
        preprocessed, annotation_dicts, inference.inference_mode, model_service
    )

    orig_filename = f"{inspection_id}_orig.jpg"
    ann_filename = f"{inspection_id}_ann.jpg"
    xai_filename = f"{inspection_id}_xai.jpg"
    save_rgb_image(preprocessed, settings.upload_path / orig_filename)
    save_rgb_image(annotated_rgb, settings.annotated_path / ann_filename)
    save_rgb_image(xai_rgb, settings.annotated_path / xai_filename)

    if total_regions == 0:
        summary_text = (
            f"No road surface damage detected above confidence threshold "
            f"({conf_threshold or settings.MODEL_CONFIDENCE_THRESHOLD:.2f}). "
            f"Estimated Road Condition Score: {cond_score}/100 ({cond_cat})."
        )
    else:
        class_counts: Dict[str, int] = {}
        for d in detection_records:
            class_counts[d.damage_name] = class_counts.get(d.damage_name, 0) + 1
        breakdown = ", ".join(f"{cnt} {name}" for name, cnt in class_counts.items())
        summary_text = (
            f"Detected {total_regions} road damage region(s): {breakdown}. "
            f"Overall severity: {overall_severity} ({overall_score}/100); "
            f"Estimated Road Condition: {cond_score}/100 ({cond_cat}); Repair Priority: {prio_level}."
        )

    avg_confidence = (
        round(sum(d.confidence for d in detection_records) / total_regions, 4)
        if total_regions > 0
        else 0.0
    )
    metadata = {
        "total_damage_area_percent": round(total_damage_area_ratio * 100.0, 2),
        "average_confidence": avg_confidence,
        "confidence_threshold": conf_threshold or settings.MODEL_CONFIDENCE_THRESHOLD,
        "demo_mode": inference.inference_mode == "DEMO_MODE",
        "xai_note": xai_note,
        "is_grad_cam": False,
        "traffic_impact_note": traffic_note,
    }

    inspection = Inspection(
        id=inspection_id,
        filename=safe_name,
        original_image_path=orig_filename,
        annotated_image_path=ann_filename,
        explanation_image_path=xai_filename,
        explanation_method=xai_method,
        image_width=width,
        image_height=height,
        total_detections=total_regions,
        overall_severity_score=overall_score,
        overall_severity=overall_severity,
        condition_score=cond_score,
        condition_category=cond_cat,
        condition_explanation=json.dumps({"text": cond_expl, "factors": cond_factors}),
        priority_score=prio_score,
        priority_level=prio_level,
        priority_explanation=json.dumps(
            {"text": prio_expl, "factors": prio_factors, "traffic_note": traffic_note}
        ),
        latitude=latitude,
        longitude=longitude,
        location_label=location_label.strip() if location_label else None,
        location_source=location_source.upper() if location_source else ("MANUAL" if latitude is not None else None),
        road_segment_id=segment.id if segment else None,
        maintenance_status="OPEN",
        inference_mode=inference.inference_mode,
        model_name=inference.model_name,
        processing_time_ms=inference.processing_time_ms,
        summary=summary_text,
        metadata_json=json.dumps(metadata),
        detections=detection_records,
    )

    try:
        db.add(inspection)
        db.commit()
        db.refresh(inspection)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to persist inspection record: {exc}",
        ) from exc

    return inspection_to_schema(inspection)


def update_inspection_metadata(
    db: Session, inspection_id: str, payload: InspectionLocationUpdate
) -> InspectionOut:
    insp = get_inspection_or_404(db, inspection_id)
    data = payload.model_dump(exclude_unset=True)

    if ("latitude" in data or "longitude" in data) and (
        (data.get("latitude", insp.latitude) is None)
        != (data.get("longitude", insp.longitude) is None)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both latitude and longitude must be provided together.",
        )

    seg: Optional[RoadSegment] = insp.road_segment
    if "road_segment_id" in data:
        if data["road_segment_id"]:
            seg = db.query(RoadSegment).filter(RoadSegment.id == data["road_segment_id"]).first()
            if seg is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Road segment '{data['road_segment_id']}' was not found.",
                )
        else:
            seg = None

    for field, val in data.items():
        setattr(insp, field, val)

    # Recompute priority if segment changed
    total_area = sum(d.bbox_area_ratio for d in insp.detections)
    cls_list = sorted({d.damage_class for d in insp.detections})
    p_score, p_level, p_factors, p_expl, traffic_note = calculate_repair_priority(
        overall_severity_score=insp.overall_severity_score,
        total_detections=insp.total_detections,
        total_damage_area_ratio=total_area,
        damage_classes=cls_list,
        created_at=insp.created_at,
        traffic_volume_aadt=seg.traffic_volume_aadt if seg else None,
        traffic_level=seg.traffic_level if seg else "UNSPECIFIED",
        road_importance=seg.road_importance if seg else "STANDARD",
        traffic_weight=seg.traffic_weight if seg else 1.0,
    )
    insp.priority_score = p_score
    insp.priority_level = p_level
    insp.priority_explanation = json.dumps(
        {"text": p_expl, "factors": p_factors, "traffic_note": traffic_note}
    )

    db.commit()
    db.refresh(insp)
    return inspection_to_schema(insp)


def list_inspections(
    db: Session,
    search: Optional[str] = None,
    damage_class: Optional[str] = None,
    severity: Optional[str] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    limit: int = 50,
    offset: int = 0,
) -> InspectionListResponse:
    query = db.query(Inspection).options(
        joinedload(Inspection.detections), joinedload(Inspection.road_segment)
    )

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Inspection.id.ilike(term))
            | (Inspection.filename.ilike(term))
            | (Inspection.summary.ilike(term))
            | (Inspection.location_label.ilike(term))
        )

    if severity and severity.upper() != "ALL":
        query = query.filter(Inspection.overall_severity == severity.upper())

    if damage_class and damage_class.upper() != "ALL":
        target_cls = damage_class.upper()
        query = query.filter(Inspection.detections.any(Detection.damage_class == target_cls))

    sort_col = (
        Inspection.overall_severity_score
        if sort_by == "severity"
        else (Inspection.priority_score if sort_by == "priority" else Inspection.created_at)
    )
    order_fn = asc if sort_order.lower() == "asc" else desc
    total = query.count()
    items = query.order_by(order_fn(sort_col)).offset(offset).limit(limit).all()

    return InspectionListResponse(
        total=total,
        items=[inspection_to_summary(item) for item in items],
    )


def get_inspection_or_404(db: Session, inspection_id: str) -> Inspection:
    inspection = (
        db.query(Inspection)
        .options(joinedload(Inspection.detections), joinedload(Inspection.road_segment))
        .filter(Inspection.id == inspection_id)
        .first()
    )
    if inspection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inspection '{inspection_id}' was not found.",
        )
    return inspection


def delete_inspection_record(db: Session, inspection_id: str) -> None:
    inspection = get_inspection_or_404(db, inspection_id)
    orig_file = settings.upload_path / inspection.original_image_path
    ann_file = settings.annotated_path / inspection.annotated_image_path
    xai_file = (
        settings.annotated_path / inspection.explanation_image_path
        if inspection.explanation_image_path
        else None
    )

    try:
        db.delete(inspection)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete inspection: {exc}",
        ) from exc

    for path in (orig_file, ann_file, xai_file):
        if path is not None:
            try:
                if path.exists() and path.is_file():
                    path.unlink()
            except OSError:
                pass


def get_map_markers(
    db: Session,
    severity: Optional[str] = None,
    damage_class: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> MapDataResponse:
    all_count = db.query(Inspection).count()
    query = (
        db.query(Inspection)
        .options(joinedload(Inspection.detections), joinedload(Inspection.road_segment))
        .filter(Inspection.latitude.isnot(None), Inspection.longitude.isnot(None))
    )
    geotagged_total = query.count()

    if severity and severity.upper() != "ALL":
        query = query.filter(Inspection.overall_severity == severity.upper())

    if damage_class and damage_class.upper() != "ALL":
        query = query.filter(Inspection.detections.any(Detection.damage_class == damage_class.upper()))

    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from)
            query = query.filter(Inspection.created_at >= dt_from)
        except ValueError:
            pass

    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to)
            if len(date_to) <= 10:
                dt_to = dt_to.replace(hour=23, minute=59, second=59)
            query = query.filter(Inspection.created_at <= dt_to)
        except ValueError:
            pass

    rows = query.order_by(Inspection.created_at.desc()).all()
    markers: List[MapMarkerItem] = []
    for insp in rows:
        unique_classes: List[str] = []
        unique_names: List[str] = []
        for det in insp.detections:
            if det.damage_class not in unique_classes:
                unique_classes.append(det.damage_class)
                unique_names.append(det.damage_name)
        markers.append(
            MapMarkerItem(
                id=insp.id,
                filename=insp.filename,
                latitude=float(insp.latitude),
                longitude=float(insp.longitude),
                location_label=insp.location_label,
                location_source=insp.location_source,
                created_at=insp.created_at,
                total_detections=insp.total_detections,
                overall_severity_score=insp.overall_severity_score,
                overall_severity=insp.overall_severity,
                condition_score=insp.condition_score,
                condition_category=insp.condition_category,
                priority_level=insp.priority_level,
                priority_score=insp.priority_score,
                damage_classes=unique_classes,
                damage_names=unique_names,
                original_image_url=build_image_url(insp.original_image_path),
                annotated_image_url=build_image_url(insp.annotated_image_path),
                road_segment_id=insp.road_segment_id,
                road_segment_name=insp.road_segment.name if insp.road_segment else None,
            )
        )

    return MapDataResponse(
        total_geotagged=geotagged_total,
        total_without_gps=max(0, all_count - geotagged_total),
        markers=markers,
    )


def compute_analytics(db: Session) -> AnalyticsResponse:
    inspections = (
        db.query(Inspection)
        .options(joinedload(Inspection.detections), joinedload(Inspection.road_segment))
        .order_by(Inspection.created_at.desc())
        .all()
    )

    total_segments = db.query(RoadSegment).count()
    total_videos = db.query(VideoInspection).count()
    pending_tasks = db.query(MaintenanceTask).filter(MaintenanceTask.status == "Pending").count()
    in_progress_tasks = (
        db.query(MaintenanceTask).filter(MaintenanceTask.status == "In Progress").count()
    )
    completed_tasks = db.query(MaintenanceTask).filter(MaintenanceTask.status == "Completed").count()

    total_inspections = len(inspections)
    all_detections = [det for insp in inspections for det in insp.detections]
    total_detections = len(all_detections)

    if total_inspections == 0:
        empty_categories = [
            CategoryCount(
                damage_class=code,
                damage_name=meta["name"],
                count=0,
                avg_confidence=0.0,
                avg_severity=0.0,
                color=meta["color_hex"],
            )
            for code, meta in DAMAGE_CLASSES.items()
        ]
        empty_severities = [
            SeverityDistributionItem(
                severity=level,
                count=0,
                percentage=0.0,
                color=SEVERITY_HEX_COLORS[level],
            )
            for level in ("HIGH", "MEDIUM", "LOW")
        ]
        return AnalyticsResponse(
            total_inspections=0,
            total_detections=0,
            avg_detections_per_inspection=0.0,
            high_severity_count=0,
            medium_severity_count=0,
            low_severity_count=0,
            no_damage_inspections=0,
            high_severity_percentage=0.0,
            most_frequent_damage=None,
            most_frequent_damage_class=None,
            avg_severity_score=0.0,
            avg_condition_score=100.0,
            total_segments=total_segments,
            geotagged_inspections=0,
            total_video_inspections=total_videos,
            pending_tasks_count=pending_tasks,
            in_progress_tasks_count=in_progress_tasks,
            completed_tasks_count=completed_tasks,
            critical_priority_count=0,
            high_priority_count=0,
            category_distribution=empty_categories,
            severity_distribution=empty_severities,
            inspections_over_time=[],
            recent_inspections=[],
        )

    insp_df = pd.DataFrame(
        [
            {
                "id": insp.id,
                "date": insp.created_at.strftime("%Y-%m-%d"),
                "detections": insp.total_detections,
                "overall_severity": insp.overall_severity,
                "overall_severity_score": insp.overall_severity_score,
                "condition_score": insp.condition_score,
                "priority_level": insp.priority_level,
                "has_gps": insp.latitude is not None and insp.longitude is not None,
            }
            for insp in inspections
        ]
    )

    high_count = sum(1 for d in all_detections if d.severity_category == "HIGH")
    medium_count = sum(1 for d in all_detections if d.severity_category == "MEDIUM")
    low_count = sum(1 for d in all_detections if d.severity_category == "LOW")
    no_damage_count = int((insp_df["detections"] == 0).sum())
    geotagged_count = int(insp_df["has_gps"].sum())
    avg_condition_score = round(float(insp_df["condition_score"].mean()), 1)
    critical_prio = int((insp_df["priority_level"] == "CRITICAL").sum())
    high_prio = int((insp_df["priority_level"] == "HIGH").sum())

    if total_detections > 0:
        det_df = pd.DataFrame(
            [
                {
                    "damage_class": d.damage_class,
                    "damage_name": d.damage_name,
                    "confidence": d.confidence,
                    "severity_score": d.severity_score,
                    "severity_category": d.severity_category,
                }
                for d in all_detections
            ]
        )
        cat_counts = []
        for code, meta in DAMAGE_CLASSES.items():
            subset = det_df[det_df["damage_class"] == code]
            cat_counts.append(
                CategoryCount(
                    damage_class=code,
                    damage_name=meta["name"],
                    count=int(len(subset)),
                    avg_confidence=round(float(subset["confidence"].mean()), 4) if len(subset) else 0.0,
                    avg_severity=round(float(subset["severity_score"].mean()), 1) if len(subset) else 0.0,
                    color=meta["color_hex"],
                )
            )
        freq_series = det_df["damage_class"].value_counts()
        top_class = str(freq_series.index[0])
        top_name = DAMAGE_CLASSES.get(top_class, {}).get("name", top_class)
        avg_sev_score = round(float(det_df["severity_score"].mean()), 1)
        high_pct = round((high_count / total_detections) * 100.0, 1)
    else:
        cat_counts = [
            CategoryCount(
                damage_class=code,
                damage_name=meta["name"],
                count=0,
                avg_confidence=0.0,
                avg_severity=0.0,
                color=meta["color_hex"],
            )
            for code, meta in DAMAGE_CLASSES.items()
        ]
        top_class = None
        top_name = None
        avg_sev_score = 0.0
        high_pct = 0.0

    sev_dist = []
    for level, cnt in (("HIGH", high_count), ("MEDIUM", medium_count), ("LOW", low_count)):
        pct = round((cnt / total_detections) * 100.0, 1) if total_detections > 0 else 0.0
        sev_dist.append(
            SeverityDistributionItem(
                severity=level,
                count=cnt,
                percentage=pct,
                color=SEVERITY_HEX_COLORS[level],
            )
        )

    timeline_df = (
        insp_df.groupby("date", as_index=False)
        .agg(
            inspections=("id", "count"),
            detections=("detections", "sum"),
            high_severity=("overall_severity", lambda s: int((s == "HIGH").sum())),
        )
        .sort_values("date")
    )
    timeline = [
        TimelineItem(
            date=str(row["date"]),
            inspections=int(row["inspections"]),
            detections=int(row["detections"]),
            high_severity=int(row["high_severity"]),
        )
        for _, row in timeline_df.iterrows()
    ]

    return AnalyticsResponse(
        total_inspections=total_inspections,
        total_detections=total_detections,
        avg_detections_per_inspection=round(total_detections / total_inspections, 2),
        high_severity_count=high_count,
        medium_severity_count=medium_count,
        low_severity_count=low_count,
        no_damage_inspections=no_damage_count,
        high_severity_percentage=high_pct,
        most_frequent_damage=top_name,
        most_frequent_damage_class=top_class,
        avg_severity_score=avg_sev_score,
        avg_condition_score=avg_condition_score,
        total_segments=total_segments,
        geotagged_inspections=geotagged_count,
        total_video_inspections=total_videos,
        pending_tasks_count=pending_tasks,
        in_progress_tasks_count=in_progress_tasks,
        completed_tasks_count=completed_tasks,
        critical_priority_count=critical_prio,
        high_priority_count=high_prio,
        category_distribution=cat_counts,
        severity_distribution=sev_dist,
        inspections_over_time=timeline,
        recent_inspections=[inspection_to_summary(i) for i in inspections[:6]],
    )
