import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import DAMAGE_CLASSES, settings
from app.models.inspection import Inspection, MaintenanceTask, RoadSegment
from app.schemas.inspection import (
    MaintenanceTaskCreate,
    MaintenanceTaskOut,
    MaintenanceTaskUpdate,
    PriorityRankItem,
    PriorityRankingResponse,
    RoadSegmentCreate,
    RoadSegmentDetailOut,
    RoadSegmentOut,
    RoadSegmentUpdate,
    SegmentComparisonOut,
)
from app.services.image_processing import save_rgb_image
from app.services.inspection_service import inspection_to_summary
from app.services.priority_ranking import PriorityWeights, calculate_repair_priority
from app.utils.file_utils import validate_and_decode_image


def generate_segment_id() -> str:
    return f"SEG-{uuid.uuid4().hex[:8].upper()}"


def generate_task_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"TASK-{stamp}-{uuid.uuid4().hex[:6].upper()}"


def task_to_schema(task: MaintenanceTask) -> MaintenanceTaskOut:
    return MaintenanceTaskOut(
        id=task.id,
        title=task.title,
        description=task.description,
        inspection_id=task.inspection_id,
        video_inspection_id=task.video_inspection_id,
        road_segment_id=task.road_segment_id,
        road_segment_name=task.road_segment.name if task.road_segment else None,
        assigned_to=task.assigned_to,
        priority=task.priority,
        status=task.status,
        target_date=task.target_date,
        completed_at=task.completed_at,
        notes=task.notes,
        before_image_url=f"/api/images/{task.before_image_path}" if task.before_image_path else None,
        after_image_url=f"/api/images/{task.after_image_path}" if task.after_image_path else None,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def segment_to_schema(seg: RoadSegment) -> RoadSegmentOut:
    insps = sorted(seg.inspections, key=lambda x: x.created_at, reverse=True)
    latest = insps[0] if insps else None

    if latest is not None:
        # Compute live traffic-aware priority for latest inspection on this segment
        total_area = sum(d.bbox_area_ratio for d in latest.detections)
        cls_list = sorted({d.damage_class for d in latest.detections})
        p_score, p_level, _, _, _ = calculate_repair_priority(
            overall_severity_score=latest.overall_severity_score,
            total_detections=latest.total_detections,
            total_damage_area_ratio=total_area,
            damage_classes=cls_list,
            created_at=latest.created_at,
            traffic_volume_aadt=seg.traffic_volume_aadt,
            traffic_level=seg.traffic_level,
            road_importance=seg.road_importance,
            traffic_weight=seg.traffic_weight,
        )
    else:
        p_score, p_level = 0.0, "LOW"

    open_tasks = sum(1 for t in seg.maintenance_tasks if t.status in ("Pending", "In Progress"))
    completed_tasks = sum(1 for t in seg.maintenance_tasks if t.status == "Completed")

    return RoadSegmentOut(
        id=seg.id,
        segment_code=seg.segment_code,
        name=seg.name,
        road_category=seg.road_category,
        road_importance=seg.road_importance,
        traffic_volume_aadt=seg.traffic_volume_aadt,
        traffic_level=seg.traffic_level,
        traffic_weight=seg.traffic_weight,
        latitude=seg.latitude,
        longitude=seg.longitude,
        length_km=seg.length_km,
        notes=seg.notes,
        created_at=seg.created_at,
        updated_at=seg.updated_at,
        inspection_count=len(insps),
        latest_condition_score=latest.condition_score if latest else None,
        latest_condition_category=latest.condition_category if latest else None,
        latest_priority_score=p_score,
        latest_priority_level=p_level,
        open_tasks_count=open_tasks,
        completed_tasks_count=completed_tasks,
    )


def create_road_segment(db: Session, payload: RoadSegmentCreate) -> RoadSegmentOut:
    existing = (
        db.query(RoadSegment)
        .filter(RoadSegment.segment_code == payload.segment_code.strip())
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Segment code '{payload.segment_code}' already exists.",
        )

    seg = RoadSegment(
        id=generate_segment_id(),
        segment_code=payload.segment_code.strip().upper(),
        name=payload.name.strip(),
        road_category=payload.road_category.strip(),
        road_importance=payload.road_importance.upper(),
        traffic_volume_aadt=payload.traffic_volume_aadt,
        traffic_level=payload.traffic_level.upper(),
        traffic_weight=payload.traffic_weight,
        latitude=payload.latitude,
        longitude=payload.longitude,
        length_km=payload.length_km,
        notes=payload.notes,
    )
    db.add(seg)
    db.commit()
    db.refresh(seg)
    return segment_to_schema(seg)


def list_road_segments(db: Session) -> List[RoadSegmentOut]:
    segments = (
        db.query(RoadSegment)
        .options(
            joinedload(RoadSegment.inspections).joinedload(Inspection.detections),
            joinedload(RoadSegment.maintenance_tasks),
        )
        .order_by(RoadSegment.updated_at.desc())
        .all()
    )
    return [segment_to_schema(s) for s in segments]


def get_segment_or_404(db: Session, segment_id: str) -> RoadSegment:
    seg = (
        db.query(RoadSegment)
        .options(
            joinedload(RoadSegment.inspections).joinedload(Inspection.detections),
            joinedload(RoadSegment.maintenance_tasks),
        )
        .filter(RoadSegment.id == segment_id)
        .first()
    )
    if seg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Road segment '{segment_id}' was not found.",
        )
    return seg


def build_segment_comparison(inspections: List[Inspection]) -> SegmentComparisonOut:
    """
    Compare the two most recent inspections on a road segment.
    Does not assume individual bounding boxes represent the exact same physical defect
    across separate capture sessions; clearly labels comparisons as estimated trends.
    """
    if len(inspections) < 2:
        return SegmentComparisonOut(
            has_comparison=False,
            note=(
                "At least two inspections linked to this road segment are required to compare "
                "condition and damage progression over time."
            ),
        )

    ordered = sorted(inspections, key=lambda x: x.created_at)
    prev_insp = ordered[-2]
    curr_insp = ordered[-1]

    prev_counts: Dict[str, int] = {c: 0 for c in DAMAGE_CLASSES}
    curr_counts: Dict[str, int] = {c: 0 for c in DAMAGE_CLASSES}
    for d in prev_insp.detections:
        prev_counts[d.damage_class] = prev_counts.get(d.damage_class, 0) + 1
    for d in curr_insp.detections:
        curr_counts[d.damage_class] = curr_counts.get(d.damage_class, 0) + 1

    deltas = {c: curr_counts[c] - prev_counts[c] for c in DAMAGE_CLASSES}

    return SegmentComparisonOut(
        has_comparison=True,
        note=(
            "Estimated segment-level comparison between previous and latest inspections. "
            "Because camera angle, lighting, and framing can differ between captures, "
            "counts reflect estimated image-level trends rather than 1:1 physical defect tracking."
        ),
        previous_inspection=inspection_to_summary(prev_insp),
        current_inspection=inspection_to_summary(curr_insp),
        detection_delta=curr_insp.total_detections - prev_insp.total_detections,
        severity_delta=round(curr_insp.overall_severity_score - prev_insp.overall_severity_score, 1),
        condition_score_delta=round(curr_insp.condition_score - prev_insp.condition_score, 1),
        damage_class_deltas=deltas,
    )


def get_road_segment_detail(db: Session, segment_id: str) -> RoadSegmentDetailOut:
    seg = get_segment_or_404(db, segment_id)
    ordered_desc = sorted(seg.inspections, key=lambda x: x.created_at, reverse=True)
    ordered_asc = list(reversed(ordered_desc))

    timeline = [
        {
            "inspection_id": insp.id,
            "date": insp.created_at.strftime("%Y-%m-%d %H:%M"),
            "condition_score": insp.condition_score,
            "severity_score": insp.overall_severity_score,
            "detections": insp.total_detections,
        }
        for insp in ordered_asc
    ]

    return RoadSegmentDetailOut(
        segment=segment_to_schema(seg),
        inspections=[inspection_to_summary(i) for i in ordered_desc],
        tasks=[task_to_schema(t) for t in seg.maintenance_tasks],
        comparison=build_segment_comparison(ordered_asc),
        condition_timeline=timeline,
    )


def update_road_segment(
    db: Session, segment_id: str, payload: RoadSegmentUpdate
) -> RoadSegmentOut:
    seg = get_segment_or_404(db, segment_id)
    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        if field in ("road_importance", "traffic_level") and isinstance(val, str):
            val = val.upper()
        setattr(seg, field, val)

    # Recompute priority on linked inspections whenever traffic/importance updates
    for insp in seg.inspections:
        total_area = sum(d.bbox_area_ratio for d in insp.detections)
        cls_list = sorted({d.damage_class for d in insp.detections})
        p_score, p_level, p_factors, p_expl, traffic_note = calculate_repair_priority(
            overall_severity_score=insp.overall_severity_score,
            total_detections=insp.total_detections,
            total_damage_area_ratio=total_area,
            damage_classes=cls_list,
            created_at=insp.created_at,
            traffic_volume_aadt=seg.traffic_volume_aadt,
            traffic_level=seg.traffic_level,
            road_importance=seg.road_importance,
            traffic_weight=seg.traffic_weight,
        )
        insp.priority_score = p_score
        insp.priority_level = p_level
        insp.priority_explanation = json.dumps(
            {"text": p_expl, "factors": p_factors, "traffic_note": traffic_note}
        )

    db.commit()
    db.refresh(seg)
    return segment_to_schema(seg)


def delete_road_segment(db: Session, segment_id: str) -> None:
    seg = get_segment_or_404(db, segment_id)
    db.delete(seg)
    db.commit()


def create_maintenance_task(
    db: Session, payload: MaintenanceTaskCreate
) -> MaintenanceTaskOut:
    before_img: Optional[str] = None
    resolved_segment_id = payload.road_segment_id

    if payload.inspection_id:
        insp = db.query(Inspection).filter(Inspection.id == payload.inspection_id).first()
        if insp is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inspection '{payload.inspection_id}' was not found.",
            )
        before_img = insp.annotated_image_path
        if not resolved_segment_id:
            resolved_segment_id = insp.road_segment_id
        if payload.status == "Completed":
            insp.maintenance_status = "REPAIRED"
        elif payload.status == "In Progress":
            insp.maintenance_status = "IN_PROGRESS"
        else:
            insp.maintenance_status = "SCHEDULED"

    if resolved_segment_id:
        seg = db.query(RoadSegment).filter(RoadSegment.id == resolved_segment_id).first()
        if seg is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Road segment '{resolved_segment_id}' was not found.",
            )

    completed_at = datetime.now(timezone.utc) if payload.status == "Completed" else None
    task = MaintenanceTask(
        id=generate_task_id(),
        title=payload.title.strip(),
        description=payload.description.strip(),
        inspection_id=payload.inspection_id,
        video_inspection_id=payload.video_inspection_id,
        road_segment_id=resolved_segment_id,
        assigned_to=payload.assigned_to.strip() or "Unassigned",
        priority=payload.priority.upper(),
        status=payload.status,
        target_date=payload.target_date,
        completed_at=completed_at,
        notes=payload.notes,
        before_image_path=before_img,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task_to_schema(task)


def list_maintenance_tasks(
    db: Session,
    status_filter: Optional[str] = None,
    priority_filter: Optional[str] = None,
    road_segment_id: Optional[str] = None,
) -> List[MaintenanceTaskOut]:
    query = db.query(MaintenanceTask).options(joinedload(MaintenanceTask.road_segment))
    if status_filter and status_filter.upper() != "ALL":
        query = query.filter(MaintenanceTask.status == status_filter)
    if priority_filter and priority_filter.upper() != "ALL":
        query = query.filter(MaintenanceTask.priority == priority_filter.upper())
    if road_segment_id:
        query = query.filter(MaintenanceTask.road_segment_id == road_segment_id)

    tasks = query.order_by(MaintenanceTask.created_at.desc()).all()
    return [task_to_schema(t) for t in tasks]


def update_maintenance_task(
    db: Session, task_id: str, payload: MaintenanceTaskUpdate
) -> MaintenanceTaskOut:
    task = (
        db.query(MaintenanceTask)
        .options(joinedload(MaintenanceTask.road_segment))
        .filter(MaintenanceTask.id == task_id)
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Maintenance task '{task_id}' was not found.",
        )

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        setattr(task, field, val)

    if payload.status is not None:
        if payload.status == "Completed":
            task.completed_at = datetime.now(timezone.utc)
        else:
            task.completed_at = None

        if task.inspection_id:
            insp = db.query(Inspection).filter(Inspection.id == task.inspection_id).first()
            if insp:
                insp.maintenance_status = (
                    "REPAIRED"
                    if payload.status == "Completed"
                    else ("IN_PROGRESS" if payload.status == "In Progress" else "SCHEDULED")
                )

    db.commit()
    db.refresh(task)
    return task_to_schema(task)


def upload_task_after_image(
    db: Session, task_id: str, file_bytes: bytes, filename: Optional[str], content_type: Optional[str]
) -> MaintenanceTaskOut:
    task = (
        db.query(MaintenanceTask)
        .options(joinedload(MaintenanceTask.road_segment))
        .filter(MaintenanceTask.id == task_id)
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Maintenance task '{task_id}' was not found.",
        )

    rgb_image, _, _, _, _ = validate_and_decode_image(file_bytes, filename, content_type)
    after_filename = f"{task.id}_after.jpg"
    save_rgb_image(rgb_image, settings.annotated_path / after_filename)
    task.after_image_path = after_filename
    db.commit()
    db.refresh(task)
    return task_to_schema(task)


def delete_maintenance_task(db: Session, task_id: str) -> None:
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == task_id).first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Maintenance task '{task_id}' was not found.",
        )
    db.delete(task)
    db.commit()


def compute_priority_rankings(
    db: Session,
    priority_filter: Optional[str] = None,
    severity_weight: Optional[float] = None,
    traffic_weight_factor: Optional[float] = None,
    sort_order: str = "desc",
) -> PriorityRankingResponse:
    weights = PriorityWeights()
    if severity_weight is not None or traffic_weight_factor is not None:
        sev_w = severity_weight if severity_weight is not None else weights.severity
        traf_w = (
            traffic_weight_factor
            if traffic_weight_factor is not None
            else weights.traffic_importance
        )
        remaining = max(0.05, 1.0 - (sev_w + traf_w))
        scale = remaining / (
            weights.detection_count
            + weights.damage_density
            + weights.damage_type
            + weights.inspection_age
        )
        weights = PriorityWeights(
            severity=round(sev_w, 3),
            traffic_importance=round(traf_w, 3),
            detection_count=round(weights.detection_count * scale, 3),
            damage_density=round(weights.damage_density * scale, 3),
            damage_type=round(weights.damage_type * scale, 3),
            inspection_age=round(weights.inspection_age * scale, 3),
        )

    inspections = (
        db.query(Inspection)
        .options(joinedload(Inspection.detections), joinedload(Inspection.road_segment))
        .all()
    )

    items: List[PriorityRankItem] = []
    for insp in inspections:
        seg = insp.road_segment
        total_area = sum(d.bbox_area_ratio for d in insp.detections)
        cls_list = sorted({d.damage_class for d in insp.detections})

        p_score, p_level, _, p_expl, traffic_note = calculate_repair_priority(
            overall_severity_score=insp.overall_severity_score,
            total_detections=insp.total_detections,
            total_damage_area_ratio=total_area,
            damage_classes=cls_list,
            created_at=insp.created_at,
            traffic_volume_aadt=seg.traffic_volume_aadt if seg else None,
            traffic_level=seg.traffic_level if seg else "UNSPECIFIED",
            road_importance=seg.road_importance if seg else "STANDARD",
            traffic_weight=seg.traffic_weight if seg else 1.0,
            weights=weights,
        )

        if priority_filter and priority_filter.upper() != "ALL" and p_level != priority_filter.upper():
            continue

        items.append(
            PriorityRankItem(
                rank=0,
                entity_type="SEGMENT" if seg else "INSPECTION",
                entity_id=insp.id,
                label=f"{seg.name} ({seg.segment_code})" if seg else insp.filename,
                sub_label=f"Inspection {insp.id}" + (f" • {seg.road_category}" if seg else ""),
                priority_score=p_score,
                priority_level=p_level,
                condition_score=insp.condition_score,
                condition_category=insp.condition_category,
                total_detections=insp.total_detections,
                overall_severity=insp.overall_severity,
                traffic_level=seg.traffic_level if seg else "UNSPECIFIED",
                traffic_volume_aadt=seg.traffic_volume_aadt if seg else None,
                road_importance=seg.road_importance if seg else "STANDARD",
                explanation=p_expl,
                traffic_impact_note=traffic_note,
                link_path=f"/inspections/{insp.id}",
            )
        )

    reverse = sort_order.lower() != "asc"
    items.sort(key=lambda x: x.priority_score, reverse=reverse)
    for idx, item in enumerate(items, start=1):
        item.rank = idx

    return PriorityRankingResponse(
        total=len(items),
        weights_used=weights.as_dict(),
        items=items,
    )
