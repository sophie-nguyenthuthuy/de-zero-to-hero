"""Khởi tạo engine SQLAlchemy 2.x, session factory và dependency get_db."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Base khai báo cho mọi model ORM."""


def _make_engine(url: str):
    """Tạo engine; bật check_same_thread=False cho SQLite (dùng trong dev/test)."""
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # PostgreSQL: pool_pre_ping tránh connection chết sau idle.
    return create_engine(url, pool_pre_ping=True)


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Dependency FastAPI: mở session, đảm bảo đóng sau request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
