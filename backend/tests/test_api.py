import sqlite3
from pathlib import Path

from sqlalchemy import create_engine

from app.db.database import init_db
from app.services.condition_index import calculate_road_condition_index, classify_condition_category
from app.services.priority_ranking import calculate_repair_priority, classify_priority_level
from app.services.recommendations import (
    RECOMMENDATION_DISCLAIMER,
    get_maintenance_recommendation,
)
from app.services.severity import (
    calculate_detection_severity,
    calculate_overall_severity,
    classify_severity_level,
)
from tests.conftest import make_synthetic_road_image, make_synthetic_road_video


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert data["inference_mode"] in {"DEMO_MODE", "TRAINED_MODEL"}
    codes = {c["code"] for c in data["supported_classes"]}
    assert codes == {"D00", "D10", "D20", "D40"}


def test_severity_condition_and_priority_engines():
    assert classify_severity_level(15.0) == "LOW"
    assert classify_severity_level(40.0) == "MEDIUM"
    assert classify_severity_level(70.0) == "HIGH"

    assert classify_condition_category(85.0) == "GOOD"
    assert classify_condition_category(65.0) == "FAIR"
    assert classify_condition_category(45.0) == "POOR"
    assert classify_condition_category(20.0) == "CRITICAL"

    assert classify_priority_level(80.0) == "CRITICAL"
    assert classify_priority_level(55.0) == "HIGH"
    assert classify_priority_level(30.0) == "MEDIUM"
    assert classify_priority_level(10.0) == "LOW"

    low_score, low_cat, factors, expl = calculate_detection_severity(
        damage_class="D00",
        confidence=0.35,
        bbox_area_ratio=0.005,
        total_regions=1,
        total_damage_area_ratio=0.005,
    )
    assert 0.0 <= low_score <= 100.0
    assert low_cat == "LOW"
    assert len(factors) == 4
    assert "preliminary" in expl.lower()

    cond_clean, cond_clean_cat, _, _ = calculate_road_condition_index([])
    assert cond_clean == 100.0
    assert cond_clean_cat == "GOOD"

    cond_dmg, _, cond_factors, cond_expl = calculate_road_condition_index(
        [{"damage_class": "D40", "severity_score": 82.0, "bbox_area_ratio": 0.10}]
    )
    assert 0.0 <= cond_dmg < 100.0
    assert len(cond_factors) == 3
    assert "higher = better" in cond_expl.lower()

    p_low_traf, _, _, _, _ = calculate_repair_priority(
        overall_severity_score=70.0,
        total_detections=3,
        total_damage_area_ratio=0.08,
        damage_classes=["D40"],
        traffic_volume_aadt=2000,
        road_importance="LOW",
        traffic_weight=0.8,
    )
    p_high_traf, _, _, _, note = calculate_repair_priority(
        overall_severity_score=70.0,
        total_detections=3,
        total_damage_area_ratio=0.08,
        damage_classes=["D40"],
        traffic_volume_aadt=45000,
        road_importance="CRITICAL",
        traffic_weight=1.4,
    )
    assert p_high_traf > p_low_traf
    assert "45,000" in note


def test_recommendations_cover_all_classes_and_severities():
    for cls in ("D00", "D10", "D20", "D40"):
        for sev in ("LOW", "MEDIUM", "HIGH"):
            rec = get_maintenance_recommendation(cls, sev)
            assert len(rec) > 20
            assert RECOMMENDATION_DISCLAIMER in rec


def test_detect_gps_xai_map_and_persistence(client, temp_env):
    img_bytes = make_synthetic_road_image(fmt="JPEG", with_damage=True)
    resp = client.post(
        "/api/detect",
        files={"file": ("nh44_km12.jpg", img_bytes, "image/jpeg")},
        data={
            "latitude": "12.9716",
            "longitude": "77.5946",
            "location_label": "NH-44 KM 12",
            "location_source": "MANUAL",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["latitude"] == 12.9716
    assert data["longitude"] == 77.5946
    assert data["location_label"] == "NH-44 KM 12"
    assert data["condition_score"] < 100.0
    assert data["explanation_image_path"] is not None
    assert (temp_env["annotated_dir"] / data["explanation_image_path"]).exists()
    assert data["metadata"]["is_grad_cam"] is False

    # Verify XAI image serves cleanly
    xai_resp = client.get(f"/api/images/{data['explanation_image_path']}")
    assert xai_resp.status_code == 200

    # Verify map endpoint returns marker and supports filtering
    map_resp = client.get("/api/map")
    assert map_resp.status_code == 200
    m_data = map_resp.json()
    assert m_data["total_geotagged"] == 1
    assert m_data["markers"][0]["id"] == data["id"]

    # Partial GPS rejected cleanly
    bad_gps = client.post(
        "/api/detect",
        files={"file": ("bad_gps.jpg", img_bytes, "image/jpeg")},
        data={"latitude": "12.97"},
    )
    assert bad_gps.status_code == 400


def test_road_segments_comparison_maintenance_and_assistant(client, temp_env):
    # Create road segment with manual traffic
    seg_resp = client.post(
        "/api/segments",
        json={
            "segment_code": "NH44-S1",
            "name": "NH-44 Northbound Section 1",
            "road_category": "National Highway",
            "road_importance": "CRITICAL",
            "traffic_volume_aadt": 38000,
            "traffic_level": "HIGH",
            "traffic_weight": 1.3,
        },
    )
    assert seg_resp.status_code == 201
    seg_id = seg_resp.json()["id"]

    # Add two inspections (damaged -> clean) to test comparison & progression
    dmg_bytes = make_synthetic_road_image(fmt="JPEG", with_damage=True)
    clean_bytes = make_synthetic_road_image(fmt="PNG", with_damage=False)

    i1 = client.post(
        "/api/detect",
        files={"file": ("before.jpg", dmg_bytes, "image/jpeg")},
        data={"road_segment_id": seg_id, "latitude": "12.97", "longitude": "77.59"},
    ).json()
    i2 = client.post(
        "/api/detect",
        files={"file": ("after.png", clean_bytes, "image/png")},
        data={"road_segment_id": seg_id},
    ).json()

    # Segment detail & comparison
    seg_detail = client.get(f"/api/segments/{seg_id}")
    assert seg_detail.status_code == 200
    sd = seg_detail.json()
    assert sd["segment"]["inspection_count"] == 2
    assert sd["comparison"]["has_comparison"] is True
    assert sd["comparison"]["condition_score_delta"] > 0

    # Priority ranking reflects traffic weight
    prio_resp = client.get("/api/priority")
    assert prio_resp.status_code == 200
    assert prio_resp.json()["total"] == 2

    # Create maintenance task & transition status + after-repair image
    task_resp = client.post(
        "/api/tasks",
        json={
            "title": "Seal cracks and patch pothole",
            "inspection_id": i1["id"],
            "road_segment_id": seg_id,
            "assigned_to": "Crew Alpha",
            "priority": "CRITICAL",
        },
    )
    assert task_resp.status_code == 201
    task_id = task_resp.json()["id"]
    assert task_resp.json()["before_image_url"] is not None

    patch_task = client.patch(
        f"/api/tasks/{task_id}",
        json={"status": "Completed", "notes": "Hot-mix patch applied."},
    )
    assert patch_task.status_code == 200
    assert patch_task.json()["status"] == "Completed"
    assert patch_task.json()["completed_at"] is not None

    after_up = client.post(
        f"/api/tasks/{task_id}/after-image",
        files={"file": ("repaired.png", clean_bytes, "image/png")},
    )
    assert after_up.status_code == 200
    assert after_up.json()["after_image_url"] is not None

    # AI Inspection Assistant queries
    for q in (
        "Which inspections have high severity damage?",
        "How many potholes have been detected?",
        "What maintenance tasks are pending?",
        "Which damages have been repaired?",
        "Summarize the latest inspection",
        "Show history of segment NH44-S1",
    ):
        aq = client.post("/api/assistant/query", json={"question": q})
        assert aq.status_code == 200
        assert len(aq.json()["answer"]) > 10

    # Segment PDF report
    seg_pdf = client.get(f"/api/report/segment/{seg_id}")
    assert seg_pdf.status_code == 200
    assert seg_pdf.content.startswith(b"%PDF-")


def test_video_inspection_and_pdf(client, tmp_path: Path):
    vid_bytes = make_synthetic_road_video(tmp_path, num_frames=10, fps=5.0)
    resp = client.post(
        "/api/videos/detect",
        files={"file": ("highway_clip.mp4", vid_bytes, "video/mp4")},
        data={"frame_interval_seconds": "0.5"},
    )
    assert resp.status_code == 200
    v_data = resp.json()
    assert v_data["id"].startswith("VID-")
    assert v_data["analyzed_frames_count"] >= 2
    assert len(v_data["frames"]) == v_data["analyzed_frames_count"]

    # Video list & detail
    assert len(client.get("/api/videos").json()) == 1
    assert client.get(f"/api/videos/{v_data['id']}").status_code == 200

    # Video PDF report
    v_pdf = client.get(f"/api/report/video/{v_data['id']}")
    assert v_pdf.status_code == 200
    assert v_pdf.content.startswith(b"%PDF-")

    # Cleanup
    assert client.delete(f"/api/videos/{v_data['id']}").status_code == 200
    assert client.get(f"/api/videos/{v_data['id']}").status_code == 404


def test_legacy_sqlite_migration_preserves_existing_records(tmp_path: Path):
    """Ensure init_db safely upgrades a legacy schema without wiping existing rows."""
    legacy_db = tmp_path / "legacy.db"
    con = sqlite3.connect(legacy_db)
    con.execute(
        """
        CREATE TABLE inspections (
            id VARCHAR(36) PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            original_image_path VARCHAR(500) NOT NULL,
            annotated_image_path VARCHAR(500) NOT NULL,
            image_width INTEGER NOT NULL,
            image_height INTEGER NOT NULL,
            created_at DATETIME NOT NULL,
            total_detections INTEGER NOT NULL,
            overall_severity_score FLOAT NOT NULL,
            overall_severity VARCHAR(16) NOT NULL,
            inference_mode VARCHAR(32) NOT NULL,
            model_name VARCHAR(128) NOT NULL,
            processing_time_ms FLOAT NOT NULL,
            summary TEXT NOT NULL,
            metadata_json TEXT NOT NULL
        )
        """
    )
    con.execute(
        """
        INSERT INTO inspections VALUES (
            'RG-LEGACY-001', 'old.jpg', 'old_orig.jpg', 'old_ann.jpg',
            640, 480, '2026-01-01 00:00:00', 1, 55.0, 'MEDIUM',
            'DEMO_MODE', 'DEMO', 12.0, 'Legacy record', '{}'
        )
        """
    )
    con.commit()
    con.close()

    eng = create_engine(f"sqlite:///{legacy_db.as_posix()}", connect_args={"check_same_thread": False})
    init_db(target_engine=eng)
    eng.dispose()

    con2 = sqlite3.connect(legacy_db)
    row = con2.execute("SELECT id, condition_score, priority_level FROM inspections WHERE id='RG-LEGACY-001'").fetchone()
    tables = {r[0] for r in con2.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    con2.close()

    assert row == ("RG-LEGACY-001", 100.0, "LOW")
    assert {"road_segments", "video_inspections", "maintenance_tasks"}.issubset(tables)


def test_file_validation_batch_and_delete(client, temp_env):
    jpg_bytes = make_synthetic_road_image(fmt="JPEG", with_damage=True)
    png_bytes = make_synthetic_road_image(fmt="PNG", with_damage=False)

    batch = client.post(
        "/api/detect/batch",
        files=[
            ("files", ("road1.jpg", jpg_bytes, "image/jpeg")),
            ("files", ("clean.png", png_bytes, "image/png")),
            ("files", ("bad.txt", b"not an image", "text/plain")),
        ],
    )
    assert batch.status_code == 200
    assert batch.json()["processed_count"] == 2
    assert batch.json()["failed_count"] == 1

    # Individual PDF + Summary PDF + Delete
    insp_id = batch.json()["inspections"][0]["id"]
    assert client.get(f"/api/report/{insp_id}").content.startswith(b"%PDF-")
    assert client.get("/api/report/summary").content.startswith(b"%PDF-")
    assert client.delete(f"/api/inspections/{insp_id}").status_code == 200
    assert client.get(f"/api/inspections/{insp_id}").status_code == 404
