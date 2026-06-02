"""Fixtures dùng chung cho mọi tier test.

Điểm nhấn giảng dạy:
- `pg_engine`: bật 1 Postgres thật bằng *testcontainers* (scope=session).
- `db_session`: mỗi test chạy trong 1 transaction rồi ROLLBACK -> sạch sẽ,
  cách ly tuyệt đối, không cần TRUNCATE.
- `client`: TestClient FastAPI, override `get_db` để dùng đúng session test.
- `frozen_now`: tiện ích đóng băng thời gian (freezegun) cho test refund.
- Tự động SKIP integration/e2e nếu không có Docker.
"""

from __future__ import annotations

import shutil
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base, get_db
from app.main import create_app
from tests import factories


def docker_available() -> bool:
    """True nếu có binary docker và daemon đang chạy."""
    if shutil.which("docker") is None:
        return False
    import subprocess

    try:
        subprocess.run(
            ["docker", "info"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        return True
    except Exception:
        return False


requires_docker = pytest.mark.skipif(
    not docker_available(),
    reason="Cần Docker để chạy testcontainers (integration/e2e).",
)


# ---------------------------------------------------------------------------
# DB thật qua testcontainers (chỉ bật khi có Docker)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def pg_engine() -> Generator[Engine, None, None]:
    """Khởi động 1 Postgres container cho cả phiên test integration/e2e."""
    if not docker_available():
        pytest.skip("Không có Docker -> bỏ qua fixture pg_engine.")

    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("postgres:16-alpine") as postgres:
        url = postgres.get_connection_url()  # postgresql+psycopg2://...
        engine = create_engine(url, pool_pre_ping=True, future=True)
        Base.metadata.create_all(bind=engine)
        yield engine
        engine.dispose()


@pytest.fixture()
def db_session(pg_engine: Engine) -> Generator[Session, None, None]:
    """Session bao trong transaction, ROLLBACK sau mỗi test để cô lập."""
    connection = pg_engine.connect()
    trans = connection.begin()
    # join_transaction_mode="create_savepoint": service gọi commit() chỉ
    # release SAVEPOINT, transaction ngoài vẫn sống -> rollback sạch cuối test.
    SessionTest = sessionmaker(
        bind=connection,
        expire_on_commit=False,
        future=True,
        join_transaction_mode="create_savepoint",
    )
    session = SessionTest()

    # Gắn session cho factory-boy.
    factories.bind_session(session)

    try:
        yield session
    finally:
        session.close()
        if trans.is_active:
            trans.rollback()
        connection.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient với get_db override -> mọi request dùng db_session."""
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
