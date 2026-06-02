"""Unit test (tier 1): rule nghiệp vụ THUẦN - không DB, không mạng.

Minh hoạ: @pytest.mark.unit, @pytest.mark.parametrize, pytest.raises.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.services import enroll_service as svc
from app.services.exceptions import (
    AlreadyEnrolledError,
    CourseFullError,
    RefundWindowClosedError,
)

pytestmark = pytest.mark.unit


# ---------------------- capacity ----------------------
@pytest.mark.parametrize(
    ("active", "capacity", "should_raise"),
    [
        (0, 50, False),
        (49, 50, False),
        (50, 50, True),  # đầy
        (51, 50, True),  # vượt
    ],
)
def test_check_capacity(active: int, capacity: int, should_raise: bool) -> None:
    if should_raise:
        with pytest.raises(CourseFullError):
            svc.check_capacity(active, capacity)
    else:
        svc.check_capacity(active, capacity)  # không ném lỗi


def test_check_capacity_error_has_409_status() -> None:
    with pytest.raises(CourseFullError) as exc:
        svc.check_capacity(50, 50)
    assert exc.value.status_code == 409


# ---------------------- duplicate ----------------------
def test_check_not_duplicate_ok() -> None:
    svc.check_not_duplicate(False)


def test_check_not_duplicate_raises() -> None:
    with pytest.raises(AlreadyEnrolledError):
        svc.check_not_duplicate(True)


# ---------------------- refund window (freezegun) ----------------------
@pytest.mark.parametrize(
    ("days_after", "window", "expected"),
    [
        (0, 7, True),
        (3, 7, True),
        (7, 7, True),  # đúng hạn chót vẫn cho
        (8, 7, False),
        (30, 7, False),
    ],
)
def test_is_within_refund_window(days_after: int, window: int, expected: bool) -> None:
    enrolled = datetime(2026, 1, 1, tzinfo=UTC)
    now = datetime(2026, 1, 1 + days_after, tzinfo=UTC)
    assert svc.is_within_refund_window(enrolled, now, window) is expected


def test_check_refund_allowed_raises_after_window() -> None:
    enrolled = datetime(2026, 1, 1, tzinfo=UTC)
    now = datetime(2026, 1, 20, tzinfo=UTC)
    with pytest.raises(RefundWindowClosedError):
        svc.check_refund_allowed(enrolled, now, window_days=7)


def test_refund_window_uses_frozen_time() -> None:
    """Dùng freezegun.freeze_time để cố định 'bây giờ' khi gọi datetime.now()."""
    from freezegun import freeze_time

    enrolled = datetime(2026, 1, 1, tzinfo=UTC)
    with freeze_time("2026-01-05"):
        now = datetime.now(UTC)
        assert svc.is_within_refund_window(enrolled, now, window_days=7) is True
    with freeze_time("2026-01-20"):
        now = datetime.now(UTC)
        assert svc.is_within_refund_window(enrolled, now, window_days=7) is False


# ---------------------- progress ----------------------
@pytest.mark.parametrize(
    ("total", "done", "expected"),
    [
        (0, 0, 0.0),
        (10, 0, 0.0),
        (10, 5, 50.0),
        (3, 1, 33.33),
        (4, 4, 100.0),
    ],
)
def test_progress_percent(total: int, done: int, expected: float) -> None:
    assert svc.progress_percent(total, done) == expected


@pytest.mark.parametrize(
    ("total", "done", "eligible"),
    [
        (0, 0, False),  # không có bài -> không cấp
        (5, 4, False),
        (5, 5, True),
        (5, 6, True),  # phòng hờ done > total
    ],
)
def test_certificate_eligibility(total: int, done: int, eligible: bool) -> None:
    assert svc.is_certificate_eligible(total, done) is eligible
