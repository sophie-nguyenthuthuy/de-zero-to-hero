"""E2E test (tier 3): luồng đầy đủ qua HTTP API + Postgres thật.

Kịch bản: tạo khoá học -> thêm bài học -> tạo học viên -> ghi danh ->
hoàn thành lần lượt các bài -> tiến độ đạt 100% -> chứng chỉ được cấp.

Minh hoạ: marker @pytest.mark.e2e, kiểm tra business outcome xuyên suốt.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.conftest import requires_docker

pytestmark = [pytest.mark.e2e, requires_docker]


def test_full_learning_journey_to_certificate(client: TestClient) -> None:
    # 1) Tạo khoá học "Luyện thi IELTS"
    course = client.post(
        "/courses",
        json={"title": "Luyện thi IELTS", "price_vnd": 4_990_000, "capacity": 30},
    ).json()
    course_id = course["id"]

    # 2) Thêm 3 bài học
    lesson_ids = []
    for i in range(3):
        r = client.post(
            f"/courses/{course_id}/lessons",
            json={"title": f"Bài {i + 1}: Listening", "order_index": i},
        )
        assert r.status_code == 201
        lesson_ids.append(r.json()["id"])

    # 3) Tạo học viên & ghi danh
    student = client.post(
        "/students",
        json={"full_name": "Phạm Thị Dung", "email": "dung@hocmai.vn"},
    ).json()
    enroll = client.post(
        "/enrollments",
        json={"student_id": student["id"], "course_id": course_id},
    )
    assert enroll.status_code == 201
    enrollment_id = enroll.json()["id"]

    # 4) Hoàn thành từng bài, kiểm tra tiến độ tăng dần
    expected_pct = [33.33, 66.67, 100.0]
    for idx, lesson_id in enumerate(lesson_ids):
        r = client.post(
            f"/enrollments/{enrollment_id}/progress",
            json={"lesson_id": lesson_id},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["percent"] == expected_pct[idx]

    # 5) Sau bài cuối: 100% + cấp chứng chỉ
    final = client.get(f"/enrollments/{enrollment_id}/progress").json()
    assert final["percent"] == 100.0
    assert final["completed_lessons"] == 3
    assert final["certificate_issued"] is True


def test_refund_then_reenroll_allowed(client: TestClient) -> None:
    """Hoàn tiền rồi ghi danh lại cùng khoá -> được phép (status REFUNDED bỏ qua)."""
    course = client.post(
        "/courses",
        json={"title": "Tiếng Anh giao tiếp", "price_vnd": 1_490_000, "capacity": 10},
    ).json()
    student = client.post(
        "/students",
        json={"full_name": "Lê Hoàng Cường", "email": "cuong@hocmai.vn"},
    ).json()

    e1 = client.post(
        "/enrollments",
        json={"student_id": student["id"], "course_id": course["id"]},
    ).json()
    refund = client.post(f"/enrollments/{e1['id']}/refund")
    assert refund.status_code == 200
    assert refund.json()["status"] == "refunded"

    # Ghi danh lại được vì lượt cũ đã REFUNDED.
    e2 = client.post(
        "/enrollments",
        json={"student_id": student["id"], "course_id": course["id"]},
    )
    assert e2.status_code == 201
