"""Khởi tạo SQLAlchemy engine, session và Base ORM."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class cho mọi ORM model."""


def make_engine(database_url: str | None = None):
    """Tạo engine. Cho phép truyền URL để test dùng container DB riêng."""
    url = database_url or get_settings().database_url
    return create_engine(url, pool_pre_ping=True, future=True)


# Engine + factory mặc định cho runtime (app thật).
engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: cấp 1 session, đảm bảo đóng sau request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None) -> None:
    """Tạo toàn bộ bảng theo metadata. Dùng cho dev/test."""
    Base.metadata.create_all(bind=target_engine or engine)
