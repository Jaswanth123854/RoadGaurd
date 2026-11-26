import json
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import ALLOWED_VIDEO_EXTENSIONS, DAMAGE_CLASSES, settings
from app.models.inspection import RoadSegment, VideoFrameDetection, VideoInspection
from app.schemas.inspection import VideoFrameOut, VideoInspectionOut, VideoInspectionSummary
from app.services.condition_index import calculate_road_condition_index
from app.services.image_processing import draw_annotations, preprocess_for_inference, save_rgb_image
from app.services.model_service import ModelNotReadyError, get_model_service
from app.services.priority_ranking import calculate_repair_priority
from app.services.recommendations import get_maintenance_recommendation
from app.services.severity import calculate_detection_severity, calculate_overall_severity

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore


def generate_video_inspection_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"VID-{stamp}-{uuid.uuid4().hex[:6].upper()}"


def sanitize_video_filename(filename: Optional[str]) -> str:
    if not filename:
        return "road_video.mp4"
    base = Path(filename).name
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(base).stem).strip("._-") or "road_video"
    ext = Path(base).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        ext = ".mp4"
    return f"{stem[:90]}{ext}"


def video_to_schema(video: VideoInspection) -> VideoInspectionOut:
    try:
        meta = json.loads(video.metadata_json or "{}")
    except (ValueError, TypeError):
        meta = {}

    frames_out: List[VideoFrameOut] = []
    for fr in video.frames:
        try:
            dets = json.loads(fr.detections_json or "[]")
        except (ValueError, TypeError):
            dets = []
        frames_out.append(
            VideoFrameOut(
                id=fr.id,
                frame_index=fr.frame_index,
                timestamp_seconds=fr.timestamp_seconds,
                annotated_frame_url=f"/api/images/{fr.annotated_frame_path}",
                detections_count=fr.detections_count,
                max_severity_score=fr.max_severity_score,
                severity_category=fr.severity_category,
                detections=dets,
            )
        )

    return VideoInspectionOut(
        id=video.id,
        filename=video.filename,
        annotated_video_url=(
            f"/api/videos/{video.annotated_video_path}" if video.annotated_video_path else None
        ),
        road_segment_id=video.road_segment_id,
        road_segment_name=video.road_segment.name if video.road_segment else None,
        latitude=video.latitude,
        longitude=video.longitude,
        location_label=video.location_label,
        duration_seconds=video.duration_seconds,
        fps=video.fps,
        total_video_frames=video.total_video_frames,
        frame_interval_seconds=video.frame_interval_seconds,
        analyzed_frames_count=video.analyzed_frames_count,
        total_detections=video.total_detections,
        high_severity_count=video.high_severity_count,
        medium_severity_count=video.medium_severity_count,
        low_severity_count=video.low_severity_count,
        overall_severity_score=video.overall_severity_score,
        overall_severity=video.overall_severity,
        condition_score=video.condition_score,
        condition_category=video.condition_category,
        priority_score=video.priority_score,
        priority_level=video.priority_level,
        inference_mode=video.inference_mode,
        model_name=video.model_name,
        processing_time_ms=video.processing_time_ms,
        summary=video.summary,
        category_counts=meta.get("category_counts", {}),
        created_at=video.created_at,
        frames=frames_out,
    )


def video_to_summary(video: VideoInspection) -> VideoInspectionSummary:
    return VideoInspectionSummary(
        id=video.id,
        filename=video.filename,
        duration_seconds=video.duration_seconds,
        analyzed_frames_count=video.analyzed_frames_count,
        total_detections=video.total_detections,
        overall_severity=video.overall_severity,
        overall_severity_score=video.overall_severity_score,
        condition_score=video.condition_score,
        condition_category=video.condition_category,
        priority_level=video.priority_level,
        inference_mode=video.inference_mode,
        created_at=video.created_at,
    )


async def process_and_save_video_inspection(
    db: Session,
    upload_file: UploadFile,
    frame_interval_seconds: float = 1.0,
    confidence_threshold: Optional[float] = None,
    road_segment_id: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    location_label: Optional[str] = None,
) -> VideoInspectionOut:
    """
    Stream an uploaded road inspection video to disk, sample frames via OpenCV without
    loading the entire video into memory, run YOLO / DEMO detection on each sampled frame,
    generate annotated frames & summary video, and store records in SQLite.
    """
    if cv2 is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OpenCV is required for video processing.",
        )

    ext = Path(upload_file.filename or "").suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported video format '{ext}'. "
                f"Allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}."
            ),
        )

    segment: Optional[RoadSegment] = None
    if road_segment_id:
        segment = db.query(RoadSegment).filter(RoadSegment.id == road_segment_id).first()
        if segment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Road segment '{road_segment_id}' was not found.",
            )

    video_id = generate_video_inspection_id()
    safe_name = sanitize_video_filename(upload_file.filename)
    raw_video_filename = f"{video_id}_raw{ext}"
    raw_video_path = settings.video_path / raw_video_filename
    settings.video_path.mkdir(parents=True, exist_ok=True)
    settings.annotated_path.mkdir(parents=True, exist_ok=True)

    # Stream upload in 1 MB chunks to avoid excessive memory consumption
    total_bytes = 0
    try:
        with open(raw_video_path, "wb") as out_f:
            while True:
                chunk = await upload_file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.max_video_bytes:
                    out_f.close()
                    raw_video_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Video exceeds maximum allowed size of {settings.MAX_VIDEO_SIZE_MB} MB.",
                    )
                out_f.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        raw_video_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded video: {exc}",
        ) from exc

    if total_bytes == 0:
        raw_video_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded video file is empty.",
        )

    start_time = time.perf_counter()
    cap = cv2.VideoCapture(str(raw_video_path))
    if not cap.isOpened():
        raw_video_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to decode uploaded video file.",
        )

    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0.1 or fps > 240.0:
            fps = 24.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        interval_sec = max(0.25, float(frame_interval_seconds))
        step_frames = max(1, int(round(fps * interval_sec)))

        # Bound total analyzed frames to protect CPU/RAM on long videos
        if total_frames > 0 and (total_frames / step_frames) > settings.MAX_VIDEO_FRAMES_ANALYZED:
            step_frames = max(step_frames, int(total_frames // settings.MAX_VIDEO_FRAMES_ANALYZED) + 1)

        model_service = get_model_service()
        annotated_video_filename = f"{video_id}_annotated.mp4"
        annotated_video_full = settings.video_path / annotated_video_filename
        writer = None
        if width > 0 and height > 0:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(annotated_video_full), fourcc, max(1.0, min(10.0, 1.0 / interval_sec * 2.0)), (width, height))
            if not writer.isOpened():
                writer = None

        frame_records: List[VideoFrameDetection] = []
        all_det_dicts: List[Dict[str, Any]] = []
        all_scores: List[float] = []
        category_counts: Dict[str, int] = {code: 0 for code in DAMAGE_CLASSES}
        high_cnt = 0
        med_cnt = 0
        low_cnt = 0
        inference_mode = model_service.inference_mode
        model_name = model_service.model_name

        frame_idx = 0
        analyzed_count = 0

        while analyzed_count < settings.MAX_VIDEO_FRAMES_ANALYZED:
            grabbed = cap.grab()
            if not grabbed:
                break

            if frame_idx % step_frames == 0:
                ok, frame_bgr = cap.retrieve()
                if not ok or frame_bgr is None:
                    frame_idx += 1
                    continue

                if width <= 0 or height <= 0:
                    height, width = frame_bgr.shape[:2]

                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                preprocessed = preprocess_for_inference(frame_rgb)
                try:
                    inf = model_service.predict(preprocessed, conf_threshold=confidence_threshold)
                except ModelNotReadyError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=str(exc),
                    ) from exc

                inference_mode = inf.inference_mode
                model_name = inf.model_name
                n_reg = len(inf.detections)
                total_area = sum(d.bbox_area_ratio for d in inf.detections)

                frame_det_list: List[Dict[str, Any]] = []
                frame_scores: List[float] = []
                for raw in inf.detections:
                    sev_score, sev_cat, _, _ = calculate_detection_severity(
                        damage_class=raw.damage_class,
                        confidence=raw.confidence,
                        bbox_area_ratio=raw.bbox_area_ratio,
                        total_regions=n_reg,
                        total_damage_area_ratio=total_area,
                    )
                    rec = get_maintenance_recommendation(raw.damage_class, sev_cat)
                    det_dict = {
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
                        "recommendation": rec,
                    }
                    frame_det_list.append(det_dict)
                    all_det_dicts.append(det_dict)
                    frame_scores.append(sev_score)
                    all_scores.append(sev_score)
                    category_counts[raw.damage_class] = category_counts.get(raw.damage_class, 0) + 1
                    if sev_cat == "HIGH":
                        high_cnt += 1
                    elif sev_cat == "MEDIUM":
                        med_cnt += 1
                    else:
                        low_cnt += 1

                annotated_rgb = draw_annotations(preprocessed, frame_det_list, inference_mode)
                frame_filename = f"{video_id}_f{frame_idx}.jpg"
                save_rgb_image(annotated_rgb, settings.annotated_path / frame_filename)

                if writer is not None:
                    ann_bgr = cv2.cvtColor(annotated_rgb, cv2.COLOR_RGB2BGR)
                    if ann_bgr.shape[1] != width or ann_bgr.shape[0] != height:
                        ann_bgr = cv2.resize(ann_bgr, (width, height))
                    writer.write(ann_bgr)

                max_frame_sev = max(frame_scores) if frame_scores else 0.0
                _, frame_sev_cat = calculate_overall_severity(frame_scores)
                frame_records.append(
                    VideoFrameDetection(
                        video_inspection_id=video_id,
                        frame_index=frame_idx,
                        timestamp_seconds=round(frame_idx / fps, 2),
                        annotated_frame_path=frame_filename,
                        detections_count=len(frame_det_list),
                        max_severity_score=max_frame_sev,
                        severity_category=frame_sev_cat,
                        detections_json=json.dumps(frame_det_list),
                    )
                )
                analyzed_count += 1

            frame_idx += 1

        if writer is not None:
            writer.release()

        duration_sec = round((total_frames if total_frames > 0 else frame_idx) / fps, 2)
    finally:
        cap.release()

    if analyzed_count == 0:
        raw_video_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No readable video frames could be extracted.",
        )

    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
    overall_sev_score, overall_sev = calculate_overall_severity(all_scores)

    # Compute estimated Road Condition Score over sampled frames (normalized per frame)
    avg_area_per_frame = (
        sum(d["bbox_area_ratio"] for d in all_det_dicts) / max(1, analyzed_count)
    )
    avg_detections_per_frame = len(all_det_dicts) / max(1, analyzed_count)
    rep_dets = [
        {
            "damage_class": d["damage_class"],
            "severity_score": d["severity_score"],
            "bbox_area_ratio": d["bbox_area_ratio"] / max(1, analyzed_count),
        }
        for d in all_det_dicts[:12]
    ]
    condition_score, condition_cat, _, _ = calculate_road_condition_index(rep_dets)

    present_classes = [cls for cls, cnt in category_counts.items() if cnt > 0]
    priority_score, priority_level, _, _, _ = calculate_repair_priority(
        overall_severity_score=overall_sev_score,
        total_detections=len(all_det_dicts),
        total_damage_area_ratio=avg_area_per_frame,
        damage_classes=present_classes,
        traffic_volume_aadt=segment.traffic_volume_aadt if segment else None,
        traffic_level=segment.traffic_level if segment else "UNSPECIFIED",
        road_importance=segment.road_importance if segment else "STANDARD",
        traffic_weight=segment.traffic_weight if segment else 1.0,
    )

    ann_video_rel = (
        annotated_video_filename
        if (settings.video_path / annotated_video_filename).exists()
        and (settings.video_path / annotated_video_filename).stat().st_size > 0
        else None
    )

    summary_text = (
        f"Analyzed {analyzed_count} sampled frame(s) across {duration_sec:.1f}s video "
        f"(interval {interval_sec:.2f}s). Detected {len(all_det_dicts)} total damage instance(s) "
        f"({high_cnt} HIGH, {med_cnt} MEDIUM, {low_cnt} LOW). "
        f"Estimated Condition Score: {condition_score}/100 ({condition_cat}), Priority: {priority_level}."
    )

    video_record = VideoInspection(
        id=video_id,
        filename=safe_name,
        video_path=raw_video_filename,
        annotated_video_path=ann_video_rel,
        road_segment_id=segment.id if segment else None,
        latitude=latitude,
        longitude=longitude,
        location_label=location_label,
        duration_seconds=duration_sec,
        fps=round(fps, 2),
        total_video_frames=total_frames if total_frames > 0 else frame_idx,
        frame_interval_seconds=interval_sec,
        analyzed_frames_count=analyzed_count,
        total_detections=len(all_det_dicts),
        high_severity_count=high_cnt,
        medium_severity_count=med_cnt,
        low_severity_count=low_cnt,
        overall_severity_score=overall_sev_score,
        overall_severity=overall_sev,
        condition_score=condition_score,
        condition_category=condition_cat,
        priority_score=priority_score,
        priority_level=priority_level,
        inference_mode=inference_mode,
        model_name=model_name,
        processing_time_ms=elapsed_ms,
        summary=summary_text,
        metadata_json=json.dumps(
            {
                "category_counts": category_counts,
                "avg_detections_per_frame": round(avg_detections_per_frame, 2),
            }
        ),
        frames=frame_records,
    )

    db.add(video_record)
    db.commit()
    db.refresh(video_record)
    return video_to_schema(video_record)


def get_video_inspection_or_404(db: Session, video_id: str) -> VideoInspection:
    video = (
        db.query(VideoInspection)
        .options(joinedload(VideoInspection.frames), joinedload(VideoInspection.road_segment))
        .filter(VideoInspection.id == video_id)
        .first()
    )
    if video is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Video inspection '{video_id}' was not found.",
        )
    return video
