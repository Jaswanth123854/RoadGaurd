import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import DAMAGE_CLASSES, settings
from app.models.inspection import Inspection, RoadSegment, VideoInspection
from app.schemas.inspection import AnalyticsResponse, RoadSegmentDetailOut

NAVY = colors.HexColor("#0F172A")
BLUE = colors.HexColor("#2563EB")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
SEVERITY_BG = {
    "HIGH": colors.HexColor("#FEE2E2"),
    "CRITICAL": colors.HexColor("#FEE2E2"),
    "MEDIUM": colors.HexColor("#FFEDD5"),
    "LOW": colors.HexColor("#DCFCE7"),
    "NONE": colors.HexColor("#F1F5F9"),
}
SEVERITY_FG = {
    "HIGH": colors.HexColor("#B91C1C"),
    "CRITICAL": colors.HexColor("#B91C1C"),
    "MEDIUM": colors.HexColor("#C2410C"),
    "LOW": colors.HexColor("#15803D"),
    "NONE": colors.HexColor("#475569"),
}


def _scaled_rl_image(image_path: Path, max_width: float, max_height: float):
    if not image_path.exists():
        return Paragraph("<i>Image file unavailable</i>", getSampleStyleSheet()["Normal"])
    img = RLImage(str(image_path))
    iw, ih = float(img.imageWidth), float(img.imageHeight)
    scale = min(max_width / max(1.0, iw), max_height / max(1.0, ih))
    img.drawWidth = iw * scale
    img.drawHeight = ih * scale
    return img


def _build_header(title: str, subtitle: str):
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RT", parent=styles["Heading1"], fontSize=16, textColor=colors.white, spaceAfter=2)
    sub_style = ParagraphStyle("RS", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#CBD5E1"))
    t = Table([[Paragraph(title, title_style)], [Paragraph(subtitle, sub_style)]], colWidths=[523])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    return t


def generate_inspection_pdf(inspection: Inspection) -> bytes:
    """Build a structured PDF report for a single road inspection including GPS, Condition Index, Priority & XAI."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
        title=f"RoadGuard AI Inspection Report - {inspection.id}",
    )

    styles = getSampleStyleSheet()
    section_style = ParagraphStyle("SecH", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle("BodyS", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#1E293B"))
    cell_style = ParagraphStyle("CellS", parent=styles["Normal"], fontSize=8, leading=11, textColor=colors.HexColor("#1E293B"))
    disclaimer_style = ParagraphStyle("DiscS", parent=styles["Normal"], fontSize=8, leading=11, textColor=SLATE)

    story = [
        _build_header(
            "RoadGuard AI — Highway Road Damage Inspection Report",
            f"AI-Powered Highway Road Damage Detection &amp; Severity Assessment | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        ),
        Spacer(1, 8),
    ]

    if inspection.inference_mode == "DEMO_MODE":
        demo_banner = Table(
            [
                [
                    Paragraph(
                        "<b>DEMO MODE NOTICE:</b> Generated using OpenCV surface-contrast heuristic fallback "
                        "(trained RDD YOLO weights were not loaded). For demonstration preview only.",
                        cell_style,
                    )
                ]
            ],
            colWidths=[523],
        )
        demo_banner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#F59E0B")),
                    ("PADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.append(demo_banner)
        story.append(Spacer(1, 8))

    gps_str = (
        f"{inspection.latitude:.5f}, {inspection.longitude:.5f} ({inspection.location_source or 'GPS'})"
        if inspection.latitude is not None and inspection.longitude is not None
        else "Not provided"
    )
    if inspection.location_label:
        gps_str = f"{inspection.location_label} [{gps_str}]"
    seg_str = (
        f"{inspection.road_segment.name} ({inspection.road_segment.segment_code})"
        if inspection.road_segment
        else "Unassigned"
    )

    story.append(Paragraph("1. Inspection Overview, Location &amp; Condition Metrics", section_style))
    meta_rows = [
        ["Inspection ID", inspection.id, "Inspection Date", inspection.created_at.strftime("%Y-%m-%d %H:%M UTC")],
        ["Source Filename", inspection.filename, "Resolution", f"{inspection.image_width} x {inspection.image_height} px"],
        ["Inference Mode", inspection.inference_mode, "Road Segment", seg_str],
        ["GPS Location", gps_str, "Maintenance Status", inspection.maintenance_status or "OPEN"],
        [
            "Overall Severity",
            f"{inspection.overall_severity} ({inspection.overall_severity_score}/100)",
            "Est. Condition Score",
            f"{inspection.condition_score}/100 ({inspection.condition_category})",
        ],
        [
            "Repair Priority",
            f"{inspection.priority_level} ({inspection.priority_score}/100)",
            "Total Detections",
            str(inspection.total_detections),
        ],
    ]
    meta_table = Table(meta_rows, colWidths=[102, 159, 102, 160])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("BACKGROUND", (1, 4), (1, 4), SEVERITY_BG.get(inspection.overall_severity, LIGHT_BG)),
                ("BACKGROUND", (1, 5), (1, 5), SEVERITY_BG.get(inspection.priority_level, LIGHT_BG)),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<b>Summary:</b> {inspection.summary}", body_style))

    story.append(Paragraph("2. Visual Inspection &amp; Explainable AI Comparison", section_style))
    orig_path = settings.upload_path / inspection.original_image_path
    ann_path = settings.annotated_path / inspection.annotated_image_path

    img_cells_top = [
        Paragraph("<b>Original Road Image</b>", cell_style),
        Paragraph("<b>Annotated Detections</b>", cell_style),
    ]
    img_cells_bot = [
        _scaled_rl_image(orig_path, 245, 175),
        _scaled_rl_image(ann_path, 245, 175),
    ]
    img_table = Table([img_cells_top, img_cells_bot], colWidths=[261, 262])
    img_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("ALIGN", (0, 1), (-1, 1), "CENTER"),
                ("VALIGN", (0, 1), (-1, 1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(img_table)

    if inspection.explanation_image_path:
        xai_path = settings.annotated_path / inspection.explanation_image_path
        if xai_path.exists():
            story.append(Spacer(1, 6))
            xai_table = Table(
                [
                    [Paragraph(f"<b>Explainable AI Visualization ({inspection.explanation_method})</b>", cell_style)],
                    [_scaled_rl_image(xai_path, 340, 170)],
                ],
                colWidths=[523],
            )
            xai_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                        ("ALIGN", (0, 1), (-1, 1), "CENTER"),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(xai_table)

    story.append(Paragraph("3. Detected Road Damage &amp; Maintenance Recommendations", section_style))
    if not inspection.detections:
        story.append(Paragraph("No road damage detected above threshold.", body_style))
    else:
        det_rows = [
            [
                Paragraph("<font color='white'><b>#</b></font>", cell_style),
                Paragraph("<font color='white'><b>Damage Type</b></font>", cell_style),
                Paragraph("<font color='white'><b>Conf.</b></font>", cell_style),
                Paragraph("<font color='white'><b>Severity</b></font>", cell_style),
                Paragraph("<font color='white'><b>BBox (px)</b></font>", cell_style),
                Paragraph("<font color='white'><b>Maintenance Recommendation</b></font>", cell_style),
            ]
        ]
        for idx, det in enumerate(inspection.detections, start=1):
            bbox_str = f"[{det.bbox_x1:.0f}, {det.bbox_y1:.0f}, {det.bbox_x2:.0f}, {det.bbox_y2:.0f}]"
            det_rows.append(
                [
                    Paragraph(str(idx), cell_style),
                    Paragraph(f"<b>{det.damage_class}</b><br/>{det.damage_name}", cell_style),
                    Paragraph(f"{det.confidence * 100:.1f}%", cell_style),
                    Paragraph(f"<b>{det.severity_category}</b><br/>{det.severity_score}/100", cell_style),
                    Paragraph(bbox_str, cell_style),
                    Paragraph(det.recommendation, cell_style),
                ]
            )
        det_table = Table(det_rows, colWidths=[22, 88, 48, 64, 86, 215], repeatRows=1)
        t_style = [
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]
        for row_idx, det in enumerate(inspection.detections, start=1):
            t_style.append(("BACKGROUND", (3, row_idx), (3, row_idx), SEVERITY_BG.get(det.severity_category, LIGHT_BG)))
        det_table.setStyle(TableStyle(t_style))
        story.append(det_table)

    story.append(Spacer(1, 10))
    disclaimer_box = Table(
        [
            [
                Paragraph(
                    "<b>Engineering Disclaimer:</b> Severity scores, Estimated AI-Based Road Condition Scores "
                    "(100 = optimal, 0 = critical), repair priorities, and maintenance recommendations are "
                    "preliminary visual estimates and do not replace physical pavement testing or certified "
                    "highway engineering assessment.",
                    disclaimer_style,
                )
            ]
        ],
        colWidths=[523],
    )
    disclaimer_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(disclaimer_box)
    doc.build(story)
    return buffer.getvalue()


def generate_summary_pdf(inspections: List[Inspection], analytics: AnalyticsResponse) -> bytes:
    """Build a multi-inspection executive summary PDF report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36,
        title="RoadGuard AI Network Inspection Summary Report",
    )
    styles = getSampleStyleSheet()
    section_style = ParagraphStyle("SumSec", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=5)
    cell_style = ParagraphStyle("SumCell", parent=styles["Normal"], fontSize=8, leading=11)

    story = [
        _build_header(
            "RoadGuard AI — Multi-Inspection Network Summary",
            f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Total Inspections: {analytics.total_inspections}",
        ),
        Spacer(1, 8),
        Paragraph("1. Aggregate Network Metrics", section_style),
    ]

    kpi_rows = [
        ["Total Inspections", str(analytics.total_inspections), "Total Detections", str(analytics.total_detections)],
        ["Avg Condition Score", f"{analytics.avg_condition_score}/100", "Geotagged Records", str(analytics.geotagged_inspections)],
        ["High Severity Regions", str(analytics.high_severity_count), "Pending / Active Tasks", str(analytics.pending_tasks_count + analytics.in_progress_tasks_count)],
        ["Top Damage Category", analytics.most_frequent_damage or "N/A", "Video Inspections", str(analytics.total_video_inspections)],
    ]
    kpi_table = Table(kpi_rows, colWidths=[125, 136, 130, 132])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ]
        )
    )
    story.append(kpi_table)

    story.append(Paragraph("2. Damage Category Breakdown", section_style))
    cat_rows = [
        [
            Paragraph("<font color='white'><b>Code</b></font>", cell_style),
            Paragraph("<font color='white'><b>Damage Category</b></font>", cell_style),
            Paragraph("<font color='white'><b>Count</b></font>", cell_style),
            Paragraph("<font color='white'><b>Avg Confidence</b></font>", cell_style),
            Paragraph("<font color='white'><b>Avg Severity</b></font>", cell_style),
        ]
    ]
    for cat in analytics.category_distribution:
        cat_rows.append(
            [
                Paragraph(cat.damage_class, cell_style),
                Paragraph(cat.damage_name, cell_style),
                Paragraph(str(cat.count), cell_style),
                Paragraph(f"{cat.avg_confidence * 100:.1f}%", cell_style),
                Paragraph(f"{cat.avg_severity}/100", cell_style),
            ]
        )
    cat_table = Table(cat_rows, colWidths=[60, 193, 70, 100, 100])
    cat_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 5)]))
    story.append(cat_table)

    story.append(Paragraph("3. Inspection Log", section_style))
    if not inspections:
        story.append(Paragraph("No inspection records stored.", cell_style))
    else:
        log_rows = [
            [
                Paragraph("<font color='white'><b>ID</b></font>", cell_style),
                Paragraph("<font color='white'><b>Filename</b></font>", cell_style),
                Paragraph("<font color='white'><b>Date</b></font>", cell_style),
                Paragraph("<font color='white'><b>Detections</b></font>", cell_style),
                Paragraph("<font color='white'><b>Severity</b></font>", cell_style),
                Paragraph("<font color='white'><b>Condition</b></font>", cell_style),
            ]
        ]
        for insp in inspections[:40]:
            log_rows.append(
                [
                    Paragraph(insp.id, cell_style),
                    Paragraph(insp.filename, cell_style),
                    Paragraph(insp.created_at.strftime("%Y-%m-%d"), cell_style),
                    Paragraph(str(insp.total_detections), cell_style),
                    Paragraph(f"{insp.overall_severity} ({insp.overall_severity_score})", cell_style),
                    Paragraph(f"{insp.condition_score}/100 ({insp.condition_category})", cell_style),
                ]
            )
        log_table = Table(log_rows, colWidths=[96, 124, 65, 58, 90, 90], repeatRows=1)
        log_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), BLUE), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 5)]))
        story.append(log_table)

    doc.build(story)
    return buffer.getvalue()


def generate_video_pdf(video: VideoInspection) -> bytes:
    """Build a PDF report for a video-based road inspection session."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36,
        title=f"RoadGuard AI Video Inspection Report - {video.id}",
    )
    styles = getSampleStyleSheet()
    section_style = ParagraphStyle("VidSec", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle("VidBody", parent=styles["Normal"], fontSize=9, leading=13)
    cell_style = ParagraphStyle("VidCell", parent=styles["Normal"], fontSize=8, leading=11)

    try:
        meta = json.loads(video.metadata_json or "{}")
    except (ValueError, TypeError):
        meta = {}
    cat_counts = meta.get("category_counts", {})

    story = [
        _build_header(
            "RoadGuard AI — Video Road Inspection Report",
            f"Video ID: {video.id} | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        ),
        Spacer(1, 8),
        Paragraph("1. Video Inspection Summary", section_style),
    ]

    info_rows = [
        ["Video Filename", video.filename, "Duration / FPS", f"{video.duration_seconds}s @ {video.fps} FPS"],
        ["Analyzed Frames", f"{video.analyzed_frames_count} (every {video.frame_interval_seconds}s)", "Total Detections", str(video.total_detections)],
        ["Severity Summary", f"HIGH: {video.high_severity_count} | MED: {video.medium_severity_count} | LOW: {video.low_severity_count}", "Overall Severity", f"{video.overall_severity} ({video.overall_severity_score}/100)"],
        ["Est. Condition Score", f"{video.condition_score}/100 ({video.condition_category})", "Repair Priority", f"{video.priority_level} ({video.priority_score}/100)"],
        ["Inference Mode", video.inference_mode, "Model", video.model_name],
    ]
    info_table = Table(info_rows, colWidths=[105, 156, 105, 157])
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(info_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<b>Summary:</b> {video.summary}", body_style))

    story.append(Paragraph("2. Damage Category Totals", section_style))
    cat_rows = [
        [
            Paragraph("<font color='white'><b>Code</b></font>", cell_style),
            Paragraph("<font color='white'><b>Damage Class</b></font>", cell_style),
            Paragraph("<font color='white'><b>Total Detections</b></font>", cell_style),
        ]
    ]
    for code, meta_cls in DAMAGE_CLASSES.items():
        cat_rows.append([Paragraph(code, cell_style), Paragraph(meta_cls["name"], cell_style), Paragraph(str(cat_counts.get(code, 0)), cell_style)])
    cat_table = Table(cat_rows, colWidths=[80, 293, 150])
    cat_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 5)]))
    story.append(cat_table)

    story.append(Paragraph("3. Representative Annotated Video Frames", section_style))
    rep_frames = sorted(video.frames, key=lambda f: f.detections_count, reverse=True)[:4]
    if not rep_frames:
        story.append(Paragraph("No sampled frames available.", body_style))
    else:
        for i in range(0, len(rep_frames), 2):
            pair = rep_frames[i : i + 2]
            row_hdr = []
            row_img = []
            for fr in pair:
                row_hdr.append(
                    Paragraph(
                        f"<b>Frame #{fr.frame_index} (t={fr.timestamp_seconds}s)</b> — {fr.detections_count} det. ({fr.severity_category})",
                        cell_style,
                    )
                )
                row_img.append(_scaled_rl_image(settings.annotated_path / fr.annotated_frame_path, 240, 150))
            while len(row_hdr) < 2:
                row_hdr.append(Paragraph("", cell_style))
                row_img.append(Paragraph("", cell_style))
            ft = Table([row_hdr, row_img], colWidths=[261, 262])
            ft.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("ALIGN", (0, 1), (-1, 1), "CENTER"), ("PADDING", (0, 0), (-1, -1), 5)]))
            story.append(ft)
            story.append(Spacer(1, 6))

    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "Disclaimer: Video inspection metrics, Estimated Condition Scores, and maintenance priorities "
            "are AI-assisted preliminary estimates based on sampled video frames.",
            ParagraphStyle("VD", parent=styles["Normal"], fontSize=8, textColor=SLATE),
        )
    )
    doc.build(story)
    return buffer.getvalue()


def generate_segment_pdf(detail: RoadSegmentDetailOut, segment: RoadSegment) -> bytes:
    """Build a Road Segment history, progression, condition, and maintenance PDF report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36,
        title=f"RoadGuard AI Segment Report - {segment.segment_code}",
    )
    styles = getSampleStyleSheet()
    section_style = ParagraphStyle("SegSec", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle("SegBody", parent=styles["Normal"], fontSize=9, leading=13)
    cell_style = ParagraphStyle("SegCell", parent=styles["Normal"], fontSize=8, leading=11)

    seg_out = detail.segment
    story = [
        _build_header(
            f"RoadGuard AI — Road Segment Report: {seg_out.segment_code}",
            f"{seg_out.name} | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        ),
        Spacer(1, 8),
        Paragraph("1. Segment Profile, Traffic Context &amp; Current Priority", section_style),
    ]

    aadt_str = f"{seg_out.traffic_volume_aadt:,} veh/day" if seg_out.traffic_volume_aadt is not None else "Not entered"
    prof_rows = [
        ["Segment Name", seg_out.name, "Segment Code", seg_out.segment_code],
        ["Road Category", seg_out.road_category, "Importance", seg_out.road_importance],
        ["Manual Traffic (AADT)", aadt_str, "Traffic Level / Weight", f"{seg_out.traffic_level} ({seg_out.traffic_weight}x)"],
        ["Latest Condition Score", f"{seg_out.latest_condition_score}/100 ({seg_out.latest_condition_category})" if seg_out.latest_condition_score is not None else "N/A", "Current Priority", f"{seg_out.latest_priority_level} ({seg_out.latest_priority_score}/100)"],
    ]
    pt = Table(prof_rows, colWidths=[110, 151, 110, 152])
    pt.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), LIGHT_BG), ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"), ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 5), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    story.append(pt)

    story.append(Paragraph("2. Damage &amp; Condition Progression", section_style))
    comp = detail.comparison
    if comp.has_comparison:
        story.append(
            Paragraph(
                f"Detection delta: <b>{comp.detection_delta:+d}</b> | "
                f"Severity delta: <b>{comp.severity_delta:+.1f}</b> | "
                f"Condition Score delta: <b>{comp.condition_score_delta:+.1f}</b><br/><i>{comp.note}</i>",
                body_style,
            )
        )
    else:
        story.append(Paragraph(comp.note, body_style))

    story.append(Paragraph("3. Segment Inspection History", section_style))
    if not detail.inspections:
        story.append(Paragraph("No inspections linked to this segment yet.", cell_style))
    else:
        ir = [
            [
                Paragraph("<font color='white'><b>ID</b></font>", cell_style),
                Paragraph("<font color='white'><b>Date</b></font>", cell_style),
                Paragraph("<font color='white'><b>Detections</b></font>", cell_style),
                Paragraph("<font color='white'><b>Severity</b></font>", cell_style),
                Paragraph("<font color='white'><b>Condition</b></font>", cell_style),
                Paragraph("<font color='white'><b>Status</b></font>", cell_style),
            ]
        ]
        for insp in detail.inspections[:25]:
            ir.append(
                [
                    Paragraph(insp.id, cell_style),
                    Paragraph(insp.created_at.strftime("%Y-%m-%d"), cell_style),
                    Paragraph(str(insp.total_detections), cell_style),
                    Paragraph(f"{insp.overall_severity} ({insp.overall_severity_score})", cell_style),
                    Paragraph(f"{insp.condition_score}/100 ({insp.condition_category})", cell_style),
                    Paragraph(insp.maintenance_status, cell_style),
                ]
            )
        it = Table(ir, colWidths=[100, 75, 65, 95, 108, 80], repeatRows=1)
        it.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 5)]))
        story.append(it)

    story.append(Paragraph("4. Maintenance &amp; Repair Tasks", section_style))
    if not detail.tasks:
        story.append(Paragraph("No maintenance tasks recorded for this segment.", cell_style))
    else:
        tr = [
            [
                Paragraph("<font color='white'><b>Task ID</b></font>", cell_style),
                Paragraph("<font color='white'><b>Title</b></font>", cell_style),
                Paragraph("<font color='white'><b>Assigned</b></font>", cell_style),
                Paragraph("<font color='white'><b>Priority</b></font>", cell_style),
                Paragraph("<font color='white'><b>Status</b></font>", cell_style),
            ]
        ]
        for t in detail.tasks:
            tr.append(
                [
                    Paragraph(t.id, cell_style),
                    Paragraph(t.title, cell_style),
                    Paragraph(t.assigned_to, cell_style),
                    Paragraph(t.priority, cell_style),
                    Paragraph(t.status, cell_style),
                ]
            )
        tt = Table(tr, colWidths=[105, 188, 90, 65, 75], repeatRows=1)
        tt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), BLUE), ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 5)]))
        story.append(tt)

    doc.build(story)
    return buffer.getvalue()
