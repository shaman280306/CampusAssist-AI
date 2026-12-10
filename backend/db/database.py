from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase, Session
from backend.core.config import get_settings


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    """Normalize cloud PostgreSQL URLs to explicitly use the psycopg2 DBAPI."""
    raw = (url or "").strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg2://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg2://" + raw[len("postgresql://"):]
    return raw


settings = get_settings()
database_url = normalize_database_url(settings.DATABASE_URL)

connect_args = {}
if database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

# Enforce foreign keys on SQLite to match PostgreSQL referential integrity
if database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@event.listens_for(Session, "after_begin")
def _apply_postgresql_rls_on_begin(session, transaction, connection):
    """Re-apply transaction-local tenant identity across commit/refresh boundaries."""
    if connection.dialect.name == "postgresql":
        uid = session.info.get("rls_user_id")
        if uid:
            connection.execute(
                text("SELECT set_config('app.current_user_id', :uid, true)"),
                {"uid": str(uid)},
            )


def get_db():
    """FastAPI dependency providing a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initializes all relational tables."""
    from backend.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
