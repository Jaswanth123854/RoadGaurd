from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

if settings.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_storage_directories() -> None:
    """Ensure required storage directories exist on disk."""
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    settings.annotated_path.mkdir(parents=True, exist_ok=True)
    settings.reports_path.mkdir(parents=True, exist_ok=True)
    settings.video_path.mkdir(parents=True, exist_ok=True)
    settings.weights_path.parent.mkdir(parents=True, exist_ok=True)


def _apply_safe_sqlite_migrations(target_engine) -> None:
    """
    Safely add newly introduced columns to existing SQLite tables without
    deleting or overwriting existing inspection records.
    """
    if not str(target_engine.url).startswith("sqlite"):
        return

    inspection_new_columns = {
        "explanation_image_path": "VARCHAR(500)",
        "explanation_method": "VARCHAR(64) NOT NULL DEFAULT 'NONE'",
        "condition_score": "FLOAT NOT NULL DEFAULT 100.0",
        "condition_category": "VARCHAR(32) NOT NULL DEFAULT 'GOOD'",
        "condition_explanation": "TEXT NOT NULL DEFAULT ''",
        "priority_score": "FLOAT NOT NULL DEFAULT 0.0",
        "priority_level": "VARCHAR(16) NOT NULL DEFAULT 'LOW'",
        "priority_explanation": "TEXT NOT NULL DEFAULT ''",
        "latitude": "FLOAT",
        "longitude": "FLOAT",
        "location_label": "VARCHAR(255)",
        "location_source": "VARCHAR(32)",
        "road_segment_id": "VARCHAR(36)",
        "maintenance_status": "VARCHAR(32) NOT NULL DEFAULT 'OPEN'",
    }

    with target_engine.begin() as conn:
        tables = {
            row[0]
            for row in conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table'")
            ).fetchall()
        }
        if "inspections" in tables:
            existing_cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(inspections)")).fetchall()
            }
            for col_name, col_def in inspection_new_columns.items():
                if col_name not in existing_cols:
                    conn.execute(
                        text(f"ALTER TABLE inspections ADD COLUMN {col_name} {col_def}")
                    )


def init_db(target_engine=None) -> None:
    """Initialize database tables, apply safe schema upgrades, and create storage directories."""
    ensure_storage_directories()
    active_engine = target_engine or engine
    from app.models import inspection  # noqa: F401
    Base.metadata.create_all(bind=active_engine)
    _apply_safe_sqlite_migrations(active_engine)


def get_db() -> Generator:
    """Yield a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
