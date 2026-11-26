import re
from typing import Any, Dict, List

from sqlalchemy.orm import Session, joinedload

from app.core.config import DAMAGE_CLASSES
from app.models.inspection import (
    Detection,
    Inspection,
    MaintenanceTask,
    RoadSegment,
    VideoInspection,
)
from app.schemas.inspection import AssistantQueryResponse, AssistantReference


def answer_inspection_question(db: Session, question: str) -> AssistantQueryResponse:
    """
    Structured, database-backed AI Inspection Assistant.
    Answers analytical queries strictly from SQLite records via predefined safe
    SQLAlchemy queries—never executing arbitrary AI-generated SQL and never fabricating data.
    """
    q = question.strip()
    ql = q.lower()
    refs: List[AssistantReference] = []

    # 1. Pending / In-Progress / Repaired Maintenance Tasks
    if any(k in ql for k in ("pending", "task", "work order", "repaired", "fixed", "completed")):
        if any(k in ql for k in ("repaired", "fixed", "completed", "done")):
            completed = (
                db.query(MaintenanceTask)
                .filter(MaintenanceTask.status == "Completed")
                .order_by(MaintenanceTask.completed_at.desc(), MaintenanceTask.updated_at.desc())
                .all()
            )
            if not completed:
                return AssistantQueryResponse(
                    question=q,
                    intent="completed_repairs",
                    answer="No maintenance tasks have been marked as Completed yet in the database.",
                    data_used={"completed_tasks_count": 0},
                )
            lines = [f"Found {len(completed)} completed repair task(s):"]
            for t in completed[:8]:
                lines.append(
                    f"• {t.id}: {t.title} (Priority: {t.priority}, Assigned: {t.assigned_to})"
                )
                refs.append(
                    AssistantReference(type="task", id=t.id, label=t.title, link="/maintenance")
                )
            return AssistantQueryResponse(
                question=q,
                intent="completed_repairs",
                answer="\n".join(lines),
                data_used={"completed_tasks_count": len(completed)},
                references=refs,
            )

        pending = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.status.in_(["Pending", "In Progress"]))
            .order_by(MaintenanceTask.created_at.desc())
            .all()
        )
        if not pending:
            return AssistantQueryResponse(
                question=q,
                intent="pending_tasks",
                answer="There are currently 0 Pending or In Progress maintenance tasks.",
                data_used={"open_tasks_count": 0},
            )
        lines = [f"There are {len(pending)} active maintenance task(s) (Pending / In Progress):"]
        for t in pending[:8]:
            lines.append(
                f"• {t.id} [{t.status} | {t.priority}]: {t.title} — Assigned to {t.assigned_to}"
            )
            refs.append(
                AssistantReference(type="task", id=t.id, label=f"{t.title} ({t.status})", link="/maintenance")
            )
        return AssistantQueryResponse(
            question=q,
            intent="pending_tasks",
            answer="\n".join(lines),
            data_used={"open_tasks_count": len(pending)},
            references=refs,
        )

    # 2. Specific road segment history lookup
    if "segment" in ql or "history of" in ql:
        segments = db.query(RoadSegment).order_by(RoadSegment.updated_at.desc()).all()
        matched_seg = None
        for seg in segments:
            if seg.segment_code.lower() in ql or seg.name.lower() in ql or seg.id.lower() in ql:
                matched_seg = seg
                break

        if matched_seg is not None:
            seg_insps = (
                db.query(Inspection)
                .filter(Inspection.road_segment_id == matched_seg.id)
                .order_by(Inspection.created_at.desc())
                .all()
            )
            if not seg_insps:
                return AssistantQueryResponse(
                    question=q,
                    intent="segment_history",
                    answer=(
                        f"Road segment '{matched_seg.name}' ({matched_seg.segment_code}) exists, "
                        "but has 0 linked inspections yet."
                    ),
                    data_used={"segment_id": matched_seg.id, "inspection_count": 0},
                    references=[
                        AssistantReference(
                            type="segment",
                            id=matched_seg.id,
                            label=matched_seg.name,
                            link=f"/segments/{matched_seg.id}",
                        )
                    ],
                )
            lines = [
                f"History for {matched_seg.name} ({matched_seg.segment_code}) — {len(seg_insps)} inspection(s):"
            ]
            for insp in seg_insps[:8]:
                lines.append(
                    f"• {insp.id} ({insp.created_at.strftime('%Y-%m-%d')}): "
                    f"{insp.total_detections} detections, Severity {insp.overall_severity} "
                    f"({insp.overall_severity_score}/100), Condition {insp.condition_score}/100"
                )
                refs.append(
                    AssistantReference(
                        type="inspection",
                        id=insp.id,
                        label=f"{insp.id} ({insp.overall_severity})",
                        link=f"/inspections/{insp.id}",
                    )
                )
            refs.insert(
                0,
                AssistantReference(
                    type="segment",
                    id=matched_seg.id,
                    label=matched_seg.name,
                    link=f"/segments/{matched_seg.id}",
                ),
            )
            return AssistantQueryResponse(
                question=q,
                intent="segment_history",
                answer="\n".join(lines),
                data_used={"segment_id": matched_seg.id, "inspection_count": len(seg_insps)},
                references=refs,
            )

    # 3. Low condition score
    if any(k in ql for k in ("condition score", "low condition", "poor road", "worst condition")):
        low_insps = (
            db.query(Inspection)
            .filter(Inspection.condition_score < 70.0)
            .order_by(Inspection.condition_score.asc())
            .all()
        )
        if not low_insps:
            all_count = db.query(Inspection).count()
            msg = (
                "No inspections exist in the database yet."
                if all_count == 0
                else "All stored inspections currently have an estimated Condition Score of 70/100 or higher."
            )
            return AssistantQueryResponse(
                question=q,
                intent="low_condition",
                answer=msg,
                data_used={"matching_count": 0},
            )
        lines = [f"Found {len(low_insps)} inspection(s) with estimated Condition Score below 70/100:"]
        for insp in low_insps[:8]:
            lines.append(
                f"• {insp.id} ({insp.filename}): Condition {insp.condition_score}/100 "
                f"({insp.condition_category}), {insp.total_detections} detections"
            )
            refs.append(
                AssistantReference(
                    type="inspection",
                    id=insp.id,
                    label=f"{insp.id} ({insp.condition_score}/100)",
                    link=f"/inspections/{insp.id}",
                )
            )
        return AssistantQueryResponse(
            question=q,
            intent="low_condition",
            answer="\n".join(lines),
            data_used={"matching_count": len(low_insps)},
            references=refs,
        )

    # 4. Repair Priority ranking query
    if any(k in ql for k in ("priority", "urgent", "rank", "prioritize")):
        ranked = (
            db.query(Inspection)
            .order_by(Inspection.priority_score.desc())
            .limit(8)
            .all()
        )
        if not ranked:
            return AssistantQueryResponse(
                question=q,
                intent="repair_priority",
                answer="No inspection records are stored yet to rank for repair priority.",
                data_used={"count": 0},
            )
        lines = ["Top inspections ranked by Repair Priority Score (0–100):"]
        for idx, insp in enumerate(ranked, start=1):
            lines.append(
                f"{idx}. {insp.id} ({insp.filename}) — Priority: {insp.priority_level} "
                f"({insp.priority_score}/100), Condition: {insp.condition_score}/100"
            )
            refs.append(
                AssistantReference(
                    type="inspection",
                    id=insp.id,
                    label=f"#{idx} {insp.id} ({insp.priority_level})",
                    link=f"/inspections/{insp.id}",
                )
            )
        return AssistantQueryResponse(
            question=q,
            intent="repair_priority",
            answer="\n".join(lines),
            data_used={"top_count": len(ranked)},
            references=refs,
        )

    # 5. High severity damage
    if any(k in ql for k in ("high severity", "severe", "critical")):
        high_insps = (
            db.query(Inspection)
            .filter(Inspection.overall_severity == "HIGH")
            .order_by(Inspection.overall_severity_score.desc())
            .all()
        )
        if not high_insps:
            return AssistantQueryResponse(
                question=q,
                intent="high_severity",
                answer="No inspections currently have an overall HIGH severity rating.",
                data_used={"high_severity_inspections": 0},
            )
        lines = [f"Found {len(high_insps)} inspection(s) rated HIGH overall severity:"]
        for insp in high_insps[:10]:
            lines.append(
                f"• {insp.id} ({insp.filename}): Severity {insp.overall_severity_score}/100, "
                f"{insp.total_detections} detections, Priority {insp.priority_level}"
            )
            refs.append(
                AssistantReference(
                    type="inspection",
                    id=insp.id,
                    label=f"{insp.id} (HIGH)",
                    link=f"/inspections/{insp.id}",
                )
            )
        return AssistantQueryResponse(
            question=q,
            intent="high_severity",
            answer="\n".join(lines),
            data_used={"high_severity_inspections": len(high_insps)},
            references=refs,
        )

    # 6. Pothole or specific damage class counts
    if any(k in ql for k in ("pothole", "d40", "alligator", "d20", "transverse", "d10", "longitudinal", "d00")):
        target_code = "D40"
        if "alligator" in ql or "d20" in ql:
            target_code = "D20"
        elif "transverse" in ql or "d10" in ql:
            target_code = "D10"
        elif "longitudinal" in ql or "d00" in ql:
            target_code = "D00"

        target_name = DAMAGE_CLASSES[target_code]["name"]
        dets = db.query(Detection).filter(Detection.damage_class == target_code).all()
        insp_ids = sorted({d.inspection_id for d in dets})
        high_c = sum(1 for d in dets if d.severity_category == "HIGH")
        for iid in insp_ids[:6]:
            refs.append(
                AssistantReference(type="inspection", id=iid, label=iid, link=f"/inspections/{iid}")
            )
        return AssistantQueryResponse(
            question=q,
            intent="damage_class_count",
            answer=(
                f"A total of {len(dets)} {target_name} ({target_code}) region(s) have been detected "
                f"across {len(insp_ids)} image inspection(s) ({high_c} rated HIGH severity)."
            ),
            data_used={
                "damage_class": target_code,
                "count": len(dets),
                "inspection_count": len(insp_ids),
                "high_severity_count": high_c,
            },
            references=refs,
        )

    # 7. Most frequent road damages
    if any(k in ql for k in ("frequent", "most common", "breakdown", "distribution")):
        all_dets = db.query(Detection).all()
        if not all_dets:
            return AssistantQueryResponse(
                question=q,
                intent="frequent_damages",
                answer="No road damage detections are stored in the database yet.",
                data_used={"total_detections": 0},
            )
        counts: Dict[str, int] = {}
        for d in all_dets:
            counts[d.damage_class] = counts.get(d.damage_class, 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
        lines = [f"Damage frequency across {len(all_dets)} total detection(s):"]
        for code, cnt in ordered:
            name = DAMAGE_CLASSES.get(code, {}).get("name", code)
            pct = round((cnt / len(all_dets)) * 100.0, 1)
            lines.append(f"• {code} ({name}): {cnt} ({pct}%)")
        return AssistantQueryResponse(
            question=q,
            intent="frequent_damages",
            answer="\n".join(lines),
            data_used={"counts": dict(ordered), "total_detections": len(all_dets)},
        )

    # 8. Latest inspection summary
    if any(k in ql for k in ("latest", "last inspection", "most recent", "newest")):
        latest = (
            db.query(Inspection)
            .options(joinedload(Inspection.detections))
            .order_by(Inspection.created_at.desc())
            .first()
        )
        if latest is None:
            return AssistantQueryResponse(
                question=q,
                intent="latest_inspection",
                answer="No inspections have been recorded yet.",
                data_used={"found": False},
            )
        refs.append(
            AssistantReference(
                type="inspection",
                id=latest.id,
                label=f"{latest.id} ({latest.filename})",
                link=f"/inspections/{latest.id}",
            )
        )
        return AssistantQueryResponse(
            question=q,
            intent="latest_inspection",
            answer=(
                f"Latest inspection {latest.id} ({latest.filename}) on "
                f"{latest.created_at.strftime('%Y-%m-%d %H:%M UTC')}: {latest.total_detections} "
                f"detection(s), Overall Severity {latest.overall_severity} ({latest.overall_severity_score}/100), "
                f"Estimated Condition {latest.condition_score}/100 ({latest.condition_category}), "
                f"Repair Priority {latest.priority_level} ({latest.priority_score}/100). "
                f"Summary: {latest.summary}"
            ),
            data_used={"inspection_id": latest.id, "total_detections": latest.total_detections},
            references=refs,
        )

    # 9. General comparison / overview fallback
    total_insps = db.query(Inspection).count()
    total_dets = db.query(Detection).count()
    total_videos = db.query(VideoInspection).count()
    total_segments = db.query(RoadSegment).count()
    open_tasks = (
        db.query(MaintenanceTask)
        .filter(MaintenanceTask.status.in_(["Pending", "In Progress"]))
        .count()
    )
    insps = db.query(Inspection).order_by(Inspection.created_at.desc()).limit(5).all()
    for insp in insps:
        refs.append(
            AssistantReference(
                type="inspection",
                id=insp.id,
                label=f"{insp.id} ({insp.overall_severity})",
                link=f"/inspections/{insp.id}",
            )
        )

    if total_insps == 0 and total_videos == 0:
        return AssistantQueryResponse(
            question=q,
            intent="database_overview",
            answer=(
                "The RoadGuard AI database currently has 0 image inspections and 0 video inspections. "
                "Upload road images or videos first, then ask me about severity, potholes, condition scores, "
                "priorities, or maintenance tasks."
            ),
            data_used={"total_inspections": 0, "total_videos": 0},
        )

    avg_cond = (
        round(sum(i.condition_score for i in insps) / len(insps), 1) if insps else 100.0
    )
    return AssistantQueryResponse(
        question=q,
        intent="database_overview",
        answer=(
            f"Database Snapshot: {total_insps} image inspection(s), {total_dets} total detection(s), "
            f"{total_videos} video inspection(s), {total_segments} road segment(s), and "
            f"{open_tasks} active maintenance task(s). Recent {len(insps)} inspection(s) average "
            f"an estimated Condition Score of {avg_cond}/100. Ask specific questions such as "
            "'Which inspections have high severity damage?', 'How many potholes have been detected?', "
            "or 'What maintenance tasks are pending?'."
        ),
        data_used={
            "total_inspections": total_insps,
            "total_detections": total_dets,
            "total_videos": total_videos,
            "total_segments": total_segments,
            "open_tasks": open_tasks,
        },
        references=refs,
    )
