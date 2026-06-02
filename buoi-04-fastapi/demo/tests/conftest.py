"""Fixtures test: DB SQLite in-memory dùng chung, override get_db, TestClient.

Không cần Docker/Postgres để chạy test — toàn bộ in-process.
"""

# Tắt seed tự động TRƯỚC khi import app, để test tự kiểm soát dữ liệu.
import os

os.environ.setdefault("SEED_ON_STARTUP", "0")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def db_session():
    """Một engine SQLite in-memory, dùng chung qua StaticPool cho cả test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def _override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    yield TestSession
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    """TestClient gắn với DB test ở trên."""
    with TestClient(app) as c:
        yield c


def register(client, full_name, phone, cccd, password="matkhau123"):
    """Helper: đăng ký user."""
    return client.post(
        "/auth/register",
        json={"full_name": full_name, "phone": phone, "cccd": cccd, "password": password},
    )


def login(client, phone, password="matkhau123"):
    """Helper: đăng nhập, trả header Authorization."""
    resp = client.post("/auth/login", data={"username": phone, "password": password})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
