import logging
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

log = logging.getLogger("carebridge.db")


def normalize_url(url: str) -> str:
    """Accept Supabase/Heroku-style `postgres://` and `postgresql://` URLs."""
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


_url = normalize_url(get_settings().database_url)
if _url.startswith("sqlite"):  # tests only
    _kwargs: dict = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
else:
    _kwargs = {"pool_pre_ping": True, "pool_size": 5, "max_overflow": 5, "pool_recycle": 300}
    local = any(h in _url for h in ("@localhost", "@127.0.0.1", "@postgres:", "@db:"))
    if _url.startswith("postgresql") and "sslmode" not in _url and not local:
        _kwargs["connect_args"] = {"sslmode": "require"}  # Supabase requires TLS
engine = create_engine(_url, **_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def harden_postgres() -> None:
    """Supabase exposes `public` tables through its Data API. Turn on Row Level Security with no
    policies so the anon/authenticated keys can read nothing. The backend connects as the
    table owner (postgres), which bypasses RLS, so the app is unaffected."""
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            conn.execute(text(f'ALTER TABLE "{table.name}" ENABLE ROW LEVEL SECURITY'))
    log.info("Row Level Security enabled on %d tables", len(Base.metadata.tables))
