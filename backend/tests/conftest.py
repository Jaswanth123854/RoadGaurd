import io
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.database import Base, get_db, init_db
from app.main import app


@pytest.fixture()
def temp_env(tmp_path: Path, monkeypatch):
    """Isolate database and file storage directories per test."""
    db_path = tmp_path / "test_roadguard.db"
    upload_dir = tmp_path / "uploads"
    annotated_dir = tmp_path / "annotated"
    reports_dir = tmp_path / "reports"
    video_dir = tmp_path / "videos"
    for d in (upload_dir, annotated_dir, reports_dir, video_dir):
        d.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr(settings, "ANNOTATED_DIR", str(annotated_dir))
    monkeypatch.setattr(settings, "REPORTS_DIR", str(reports_dir))
    monkeypatch.setattr(settings, "VIDEO_DIR", str(video_dir))

    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    init_db(target_engine=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield {
        "upload_dir": upload_dir,
        "annotated_dir": annotated_dir,
        "video_dir": video_dir,
        "db_path": db_path,
        "engine": engine,
    }
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def client(temp_env):
    with TestClient(app) as test_client:
        yield test_client


def make_synthetic_road_image(
    fmt: str = "JPEG",
    width: int = 640,
    height: int = 480,
    with_damage: bool = True,
) -> bytes:
    """Create a realistic synthetic asphalt road image with optional dark pothole/crack shapes."""
    rng = np.random.default_rng(123)
    base = rng.integers(125, 145, size=(height, width, 3), dtype=np.uint8)
    img = Image.fromarray(base)
    draw = ImageDraw.Draw(img)

    if with_damage:
        draw.ellipse([220, 180, 340, 290], fill=(22, 22, 24))
        draw.line([(100, 60), (112, 320)], fill=(18, 18, 22), width=10)
        draw.line([(360, 350), (560, 362)], fill=(20, 20, 22), width=8)

    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def make_synthetic_road_video(tmp_path: Path, num_frames: int = 12, fps: float = 6.0) -> bytes:
    """Create a short synthetic MP4 video with road texture and dark defects."""
    out_file = tmp_path / "synthetic_road.mp4"
    width, height = 320, 240
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_file), fourcc, fps, (width, height))
    rng = np.random.default_rng(99)

    for idx in range(num_frames):
        frame = rng.integers(124, 142, size=(height, width, 3), dtype=np.uint8)
        if idx % 2 == 0:
            cv2.circle(frame, (160, 120), 28, (18, 18, 22), -1)
            cv2.line(frame, (40, 40), (48, 190), (20, 20, 24), 5)
        writer.write(frame)
    writer.release()
    return out_file.read_bytes()
