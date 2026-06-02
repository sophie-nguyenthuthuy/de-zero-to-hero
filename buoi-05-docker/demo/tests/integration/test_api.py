"""Integration test (tier 2): gọi API qua TestClient + Postgres thật.

Minh hoạ: fixture `client` (override get_db), kiểm tra HTTP status & body.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.conftest import requires_docker

pytestmark = [pytest.mark.integration, requires_docker]


def _make_student(client: TestClient, email: str = "an@hocmai.vn") -> int:
    r = client.post("/students", json={"full_name": "Nguyễn Văn An", "email": email})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _make_course(client: TestClient, capacity: int = 50) -> int:
    r = client.post(
        "/courses",
        json={"title": "Lập trình Python", "price_vnd": 1_990_000, "capacity": capacity},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_and_get_course(client: TestClient) -> None:
    cid = _make_course(client)
    r = client.get(f"/courses/{cid}")
    assert r.status_code == 200
    assert r.json()["title"] == "Lập trình Python"


def test_duplicate_email_conflict(client: TestClient) -> None:
    _make_student(client, email="trung@hocmai.vn")
    r = client.post(
        "/students",
        json={"full_name": "Trùng Email", "email": "trung@hocmai.vn"},
    )
    assert r.status_code == 409


def test_enroll_api_double_returns_409(client: TestClient) -> None:
    sid = _make_student(client)
    cid = _make_course(client)
    r1 = client.post("/enrollments", json={"student_id": sid, "course_id": cid})
    assert r1.status_code == 201
    r2 = client.post("/enrollments", json={"student_id": sid, "course_id": cid})
    assert r2.status_code == 409


def test_enroll_capacity_full_returns_409(client: TestClient) -> None:
    cid = _make_course(client, capacity=1)
    s1 = _make_student(client, email="a1@hocmai.vn")
    s2 = _make_student(client, email="a2@hocmai.vn")
    assert client.post("/enrollments", json={"student_id": s1, "course_id": cid}).status_code == 201
    r = client.post("/enrollments", json={"student_id": s2, "course_id": cid})
    assert r.status_code == 409
