from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.core.config import DAMAGE_CLASSES, settings
from app.db.database import get_db
from app.models.inspection import Inspection, VideoInspection
from app.schemas.inspection import (
    AnalyticsResponse,
    AssistantQueryRequest,
    AssistantQueryResponse,
    BatchDetectionError,
    BatchDetectionResponse,
    HealthResponse,
    InspectionListResponse,
    InspectionLocationUpdate,
    InspectionOut,
    MaintenanceTaskCreate,
    MaintenanceTaskOut,
    MaintenanceTaskUpdate,
    MapDataResponse,
    PriorityRankingResponse,
    RoadSegmentCreate,
    RoadSegmentDetailOut,
    RoadSegmentOut,
    RoadSegmentUpdate,
    VideoInspectionOut,
    VideoInspectionSummary,
)
from app.services.assistant_service import answer_inspection_question
from app.services.inspection_service import (
    compute_analytics,
    delete_inspection_record,
    get_inspection_or_404,
    get_map_markers,
    inspection_to_schema,
    list_inspections,
    run_and_save_inspection,
    update_inspection_metadata,
)
from app.services.model_service import get_model_service
from app.services.report_service import (
    generate_inspection_pdf,
    generate_segment_pdf,
    generate_summary_pdf,
    generate_video_pdf,
)
from app.services.segment_maintenance_service import (
    compute_priority_rankings,
    create_maintenance_task,
    create_road_segment,
    delete_maintenance_task,
    delete_road_segment,
    get_road_segment_detail,
    get_segment_or_404,
    list_maintenance_tasks,
    list_road_segments,
    update_maintenance_task,
    update_road_segment,
    upload_task_after_image,
)
from app.services.video_service import (
    get_video_inspection_or_404,
    process_and_save_video_inspection,
    video_to_schema,
    video_to_summary,
)
from app.utils.file_utils import validate_safe_storage_filename

router = APIRouter(prefix="/api", tags=["RoadGuard AI"])


@router.get("/health", response_model=HealthResponse, summary="Check backend and model status")
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    model_service = get_model_service()
    supported = [
        {
            "code": meta["code"],
            "name": meta["name"],
            "description": meta["description"],
            "color": meta["color_hex"],
        }
        for meta in DAMAGE_CLASSES.values()
    ]
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        model_loaded=model_service.is_model_loaded,
        inference_mode=model_service.inference_mode,
        model_name=model_service.model_name,
        weights_path=str(settings.weights_path),
        weights_found=model_service.weights_found,
        demo_fallback_enabled=settings.ENABLE_DEMO_FALLBACK,
        confidence_threshold=settings.MODEL_CONFIDENCE_THRESHOLD,
        supported_classes=supported,
        database_connected=db_ok,
    )


@router.post("/detect", response_model=InspectionOut, summary="Upload and analyze a road image")
async def detect_damage(
    file: UploadFile = File(...),
    confidence_threshold: Optional[float] = Query(
        default=None, ge=0.05, le=0.95, description="Optional override for detection confidence threshold"
    ),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
    location_label: Optional[str] = Form(default=None),
    location_source: Optional[str] = Form(default=None),
    road_segment_id: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
) -> InspectionOut:
    file_bytes = await file.read()
    return run_and_save_inspection(
        db=db,
        file_bytes=file_bytes,
        filename=file.filename,
        content_type=file.content_type,
        conf_threshold=confidence_threshold,
        latitude=latitude,
        longitude=longitude,
        location_label=location_label,
        location_source=location_source,
        road_segment_id=road_segment_id or None,
    )


@router.post(
    "/detect/batch",
    response_model=BatchDetectionResponse,
    summary="Upload and analyze multiple road images",
)
async def detect_damage_batch(
    files: List[UploadFile] = File(...),
    confidence_threshold: Optional[float] = Query(default=None, ge=0.05, le=0.95),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
    location_label: Optional[str] = Form(default=None),
    location_source: Optional[str] = Form(default=None),
    road_segment_id: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
) -> BatchDetectionResponse:
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide at least one image file.",
        )
    if len(files) > settings.MAX_BATCH_FILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch upload supports at most {settings.MAX_BATCH_FILES} images at once.",
        )

    inspections: List[InspectionOut] = []
    errors: List[BatchDetectionError] = []

    for upload in files:
        try:
            content = await upload.read()
            result = run_and_save_inspection(
                db=db,
                file_bytes=content,
                filename=upload.filename,
                content_type=upload.content_type,
                conf_threshold=confidence_threshold,
                latitude=latitude,
                longitude=longitude,
                location_label=location_label,
                location_source=location_source,
                road_segment_id=road_segment_id or None,
            )
            inspections.append(result)
        except HTTPException as exc:
            errors.append(
                BatchDetectionError(
                    filename=upload.filename or "unknown",
                    error=str(exc.detail),
                )
            )
        except Exception as exc:
            errors.append(
                BatchDetectionError(
                    filename=upload.filename or "unknown",
                    error=f"Unexpected error: {exc}",
                )
            )

    return BatchDetectionResponse(
        processed_count=len(inspections),
        failed_count=len(errors),
        inspections=inspections,
        errors=errors,
    )


@router.get("/inspections", response_model=InspectionListResponse, summary="List inspection history")
def get_inspections(
    search: Optional[str] = Query(default=None),
    damage_class: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    sort_by: str = Query(default="created_at", pattern="^(created_at|severity|priority)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> InspectionListResponse:
    return list_inspections(
        db=db,
        search=search,
        damage_class=damage_class,
        severity=severity,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@router.get("/inspections/{inspection_id}", response_model=InspectionOut, summary="Get inspection details")
def get_inspection_detail(inspection_id: str, db: Session = Depends(get_db)) -> InspectionOut:
    insp = get_inspection_or_404(db, inspection_id)
    return inspection_to_schema(insp)


@router.patch(
    "/inspections/{inspection_id}",
    response_model=InspectionOut,
    summary="Update GPS coordinates, road segment, or maintenance status on an inspection",
)
def patch_inspection_metadata(
    inspection_id: str,
    payload: InspectionLocationUpdate,
    db: Session = Depends(get_db),
) -> InspectionOut:
    return update_inspection_metadata(db, inspection_id, payload)


@router.delete("/inspections/{inspection_id}", summary="Delete an inspection record")
def delete_inspection(inspection_id: str, db: Session = Depends(get_db)) -> dict:
    delete_inspection_record(db, inspection_id)
    return {"status": "deleted", "inspection_id": inspection_id}


# ==================== GPS MAP ENDPOINT ====================

@router.get("/map", response_model=MapDataResponse, summary="Get geotagged road damage map markers")
def get_map_data(
    severity: Optional[str] = Query(default=None),
    damage_class: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> MapDataResponse:
    return get_map_markers(
        db=db,
        severity=severity,
        damage_class=damage_class,
        date_from=date_from,
        date_to=date_to,
    )


# ==================== ROAD SEGMENTS & TRAFFIC ====================

@router.get("/segments", response_model=List[RoadSegmentOut], summary="List monitored road segments")
def get_segments(db: Session = Depends(get_db)) -> List[RoadSegmentOut]:
    return list_road_segments(db)


@router.post("/segments", response_model=RoadSegmentOut, status_code=201, summary="Create a road segment")
def post_segment(payload: RoadSegmentCreate, db: Session = Depends(get_db)) -> RoadSegmentOut:
    return create_road_segment(db, payload)


@router.get("/segments/{segment_id}", response_model=RoadSegmentDetailOut, summary="Get road segment history & comparison")
def get_segment_detail_route(segment_id: str, db: Session = Depends(get_db)) -> RoadSegmentDetailOut:
    return get_road_segment_detail(db, segment_id)


@router.patch("/segments/{segment_id}", response_model=RoadSegmentOut, summary="Update road segment & traffic settings")
def patch_segment(
    segment_id: str, payload: RoadSegmentUpdate, db: Session = Depends(get_db)
) -> RoadSegmentOut:
    return update_road_segment(db, segment_id, payload)


@router.delete("/segments/{segment_id}", summary="Delete a road segment")
def delete_segment_route(segment_id: str, db: Session = Depends(get_db)) -> dict:
    delete_road_segment(db, segment_id)
    return {"status": "deleted", "segment_id": segment_id}


# ==================== REPAIR PRIORITY RANKING ====================

@router.get("/priority", response_model=PriorityRankingResponse, summary="Get intelligent repair priority ranking")
def get_priority_ranking(
    priority: Optional[str] = Query(default=None),
    severity_weight: Optional[float] = Query(default=None, ge=0.1, le=0.8),
    traffic_weight_factor: Optional[float] = Query(default=None, ge=0.0, le=0.5),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
) -> PriorityRankingResponse:
    return compute_priority_rankings(
        db=db,
        priority_filter=priority,
        severity_weight=severity_weight,
        traffic_weight_factor=traffic_weight_factor,
        sort_order=sort_order,
    )


# ==================== MAINTENANCE TASKS WORKFLOW ====================

@router.get("/tasks", response_model=List[MaintenanceTaskOut], summary="List maintenance tasks")
def get_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    road_segment_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[MaintenanceTaskOut]:
    return list_maintenance_tasks(db, status_filter, priority, road_segment_id)


@router.post("/tasks", response_model=MaintenanceTaskOut, status_code=201, summary="Create a maintenance task")
def post_task(payload: MaintenanceTaskCreate, db: Session = Depends(get_db)) -> MaintenanceTaskOut:
    return create_maintenance_task(db, payload)


@router.patch("/tasks/{task_id}", response_model=MaintenanceTaskOut, summary="Update maintenance task status or details")
def patch_task(
    task_id: str, payload: MaintenanceTaskUpdate, db: Session = Depends(get_db)
) -> MaintenanceTaskOut:
    return update_maintenance_task(db, task_id, payload)


@router.post(
    "/tasks/{task_id}/after-image",
    response_model=MaintenanceTaskOut,
    summary="Upload post-repair after image for a maintenance task",
)
async def post_task_after_image(
    task_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> MaintenanceTaskOut:
    content = await file.read()
    return upload_task_after_image(db, task_id, content, file.filename, file.content_type)


@router.delete("/tasks/{task_id}", summary="Delete a maintenance task")
def delete_task_route(task_id: str, db: Session = Depends(get_db)) -> dict:
    delete_maintenance_task(db, task_id)
    return {"status": "deleted", "task_id": task_id}


# ==================== VIDEO INSPECTION ====================

@router.post("/videos/detect", response_model=VideoInspectionOut, summary="Upload and analyze road inspection video")
async def detect_video(
    file: UploadFile = File(...),
    frame_interval_seconds: float = Form(default=1.0, ge=0.25, le=30.0),
    confidence_threshold: Optional[float] = Form(default=None),
    road_segment_id: Optional[str] = Form(default=None),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
    location_label: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
) -> VideoInspectionOut:
    return await process_and_save_video_inspection(
        db=db,
        upload_file=file,
        frame_interval_seconds=frame_interval_seconds,
        confidence_threshold=confidence_threshold,
        road_segment_id=road_segment_id or None,
        latitude=latitude,
        longitude=longitude,
        location_label=location_label,
    )


@router.get("/videos", response_model=List[VideoInspectionSummary], summary="List video inspections")
def get_videos(db: Session = Depends(get_db)) -> List[VideoInspectionSummary]:
    videos = db.query(VideoInspection).order_by(VideoInspection.created_at.desc()).all()
    return [video_to_summary(v) for v in videos]


@router.get("/videos/file/{filename}", summary="Serve annotated video file")
def serve_video_file(filename: str) -> FileResponse:
    safe_name = validate_safe_storage_filename(filename)
    candidate = (settings.video_path / safe_name).resolve()
    if candidate.parent == settings.video_path.resolve() and candidate.exists() and candidate.is_file():
        return FileResponse(path=str(candidate), media_type="video/mp4")
    raise HTTPException(status_code=404, detail="Video file not found.")


@router.get("/videos/{video_id}", response_model=VideoInspectionOut, summary="Get video inspection details")
def get_video_detail(video_id: str, db: Session = Depends(get_db)) -> VideoInspectionOut:
    video = get_video_inspection_or_404(db, video_id)
    return video_to_schema(video)


@router.delete("/videos/{video_id}", summary="Delete a video inspection")
def delete_video_route(video_id: str, db: Session = Depends(get_db)) -> dict:
    video = get_video_inspection_or_404(db, video_id)
    files_to_remove = [
        settings.video_path / video.video_path,
        settings.video_path / video.annotated_video_path if video.annotated_video_path else None,
        *[settings.annotated_path / f.annotated_frame_path for f in video.frames],
    ]
    db.delete(video)
    db.commit()
    for p in files_to_remove:
        if p is not None and p.exists() and p.is_file():
            try:
                p.unlink()
            except OSError:
                pass
    return {"status": "deleted", "video_id": video_id}


# ==================== AI INSPECTION ASSISTANT ====================

@router.post("/assistant/query", response_model=AssistantQueryResponse, summary="Ask AI Inspection Assistant")
def query_assistant(
    payload: AssistantQueryRequest, db: Session = Depends(get_db)
) -> AssistantQueryResponse:
    return answer_inspection_question(db, payload.question)


# ==================== ANALYTICS & PDF REPORTS ====================

@router.get("/analytics", response_model=AnalyticsResponse, summary="Get dashboard and analytics statistics")
def get_analytics(db: Session = Depends(get_db)) -> AnalyticsResponse:
    return compute_analytics(db)


@router.get("/report/summary", summary="Download multi-inspection summary PDF report")
def download_summary_report(db: Session = Depends(get_db)) -> Response:
    inspections = (
        db.query(Inspection)
        .options(joinedload(Inspection.detections))
        .order_by(Inspection.created_at.desc())
        .all()
    )
    analytics = compute_analytics(db)
    pdf_bytes = generate_summary_pdf(inspections, analytics)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="RoadGuard_AI_Summary_Report.pdf"'},
    )


@router.get("/report/video/{video_id}", summary="Download video inspection PDF report")
def download_video_report(video_id: str, db: Session = Depends(get_db)) -> Response:
    video = get_video_inspection_or_404(db, video_id)
    pdf_bytes = generate_video_pdf(video)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="RoadGuard_Video_{video.id}.pdf"'},
    )


@router.get("/report/segment/{segment_id}", summary="Download road segment PDF report")
def download_segment_report(segment_id: str, db: Session = Depends(get_db)) -> Response:
    seg = get_segment_or_404(db, segment_id)
    detail = get_road_segment_detail(db, segment_id)
    pdf_bytes = generate_segment_pdf(detail, seg)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="RoadGuard_Segment_{seg.segment_code}.pdf"'},
    )


@router.get("/report/{inspection_id}", summary="Download individual inspection PDF report")
def download_inspection_report(inspection_id: str, db: Session = Depends(get_db)) -> Response:
    inspection = get_inspection_or_404(db, inspection_id)
    pdf_bytes = generate_inspection_pdf(inspection)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="RoadGuard_Report_{inspection.id}.pdf"'
        },
    )


@router.get("/images/{filename}", summary="Serve stored inspection image")
def serve_inspection_image(filename: str) -> FileResponse:
    safe_filename = validate_safe_storage_filename(filename)

    for directory in (settings.annotated_path, settings.upload_path):
        candidate: Path = (directory / safe_filename).resolve()
        if candidate.parent == directory.resolve() and candidate.exists() and candidate.is_file():
            return FileResponse(path=str(candidate), media_type="image/jpeg")

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Image '{safe_filename}' was not found.",
    )
