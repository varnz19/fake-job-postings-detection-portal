from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DATABASE_URL

is_sqlite = DATABASE_URL.startswith("sqlite")

if is_sqlite:
    parsed_url = make_url(DATABASE_URL)
    db_path = parsed_url.database
    if db_path and db_path != ":memory:":
        Path(db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

engine_kwargs = {
    "pool_pre_ping": True,
}

if is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # MySQL / PostgreSQL production pool configuration
    engine_kwargs["pool_recycle"] = 2800
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20

engine = create_engine(DATABASE_URL, **engine_kwargs)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency yielding a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables and apply lightweight column migrations if needed."""
    from sqlalchemy import inspect, text
    import models.analysis  # noqa: F401

    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "job_analyses" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("job_analyses")}
        if "source_type" not in existing_cols:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE job_analyses ADD COLUMN source_type VARCHAR(32) NOT NULL DEFAULT 'job_posting'")
                )
