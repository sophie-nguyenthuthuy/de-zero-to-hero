"""Unit test (tier 1): mock Session để test orchestration KHÔNG cần DB thật.

Minh hoạ: unittest.mock.MagicMock, patch, assert_called, side_effect.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.models import Course
from app.services import enroll_service as svc
from app.services.exceptions import (
    AlreadyEnrolledError,
    CourseFullError,
    NotFoundError,
)

pytestmark = pytest.mark.unit


def _fake_course(capacity: int = 50, price: int = 1_990_000) -> Course:
    return Course(id=1, title="Lập trình Python", price_vnd=price, capacity=capacity)


def test_enroll_course_not_found_raises() -> None:
    db = MagicMock()
    db.get.return_value = None  # không có khoá học
    with pytest.raises(NotFoundError):
        svc.enroll(db, student_id=1, course_id=999)


@patch.object(svc, "_already_enrolled", return_value=True)
def test_enroll_duplicate_blocked(mock_dup: MagicMock) -> None:
    db = MagicMock()
    db.get.return_value = _fake_course()
    with pytest.raises(AlreadyEnrolledError):
        svc.enroll(db, student_id=1, course_id=1)
    mock_dup.assert_called_once()


@patch.object(svc, "_active_count", return_value=50)
@patch.object(svc, "_already_enrolled", return_value=False)
def test_enroll_capacity_full_blocked(mock_dup: MagicMock, mock_active: MagicMock) -> None:
    db = MagicMock()
    db.get.return_value = _fake_course(capacity=50)
    with pytest.raises(CourseFullError):
        svc.enroll(db, student_id=1, course_id=1)
    mock_active.assert_called_once()


@patch.object(svc, "_active_count", return_value=0)
@patch.object(svc, "_already_enrolled", return_value=False)
def test_enroll_happy_path_commits_and_adds_payment(
    mock_dup: MagicMock, mock_active: MagicMock
) -> None:
    db = MagicMock()
    db.get.return_value = _fake_course()
    svc.enroll(db, student_id=7, course_id=1)

    # Có gọi add (enrollment + payment) và commit đúng 1 lần.
    assert db.add.call_count == 2
    db.commit.assert_called_once()
