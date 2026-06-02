"""Integration test (tier 2): service chạm Postgres THẬT (testcontainers).

Minh hoạ: marker @pytest.mark.integration + requires_docker, factory-boy,
ràng buộc unique của DB thực sự hoạt động.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.models import EnrollmentStatus, Payment
from app.services import enroll_service as svc
from app.services.exceptions import (
    AlreadyEnrolledError,
    CourseFullError,
    RefundWindowClosedError,
)
from tests.conftest import requires_docker
from tests.factories import CourseFactory, LessonFactory, StudentFactory

pytestmark = [pytest.mark.integration, requires_docker]


def test_enroll_creates_enrollment_and_payment(db_session: Session) -> None:
    student = StudentFactory()
    course = CourseFactory(price_vnd=2_500_000)

    enrollment = svc.enroll(db_session, student.id, course.id)

    assert enrollment.id is not None
    assert enrollment.status == EnrollmentStatus.ACTIVE
    payment = db_session.query(Payment).filter_by(enrollment_id=enrollment.id).one()
    assert int(payment.amount_vnd) == 2_500_000


def test_enroll_double_blocked_by_rule(db_session: Session) -> None:
    student = StudentFactory()
    course = CourseFactory()
    svc.enroll(db_session, student.id, course.id)
    with pytest.raises(AlreadyEnrolledError):
        svc.enroll(db_session, student.id, course.id)


def test_enroll_respects_capacity(db_session: Session) -> None:
    course = CourseFactory(capacity=2)
    for _ in range(2):
        s = StudentFactory()
        svc.enroll(db_session, s.id, course.id)
    overflow = StudentFactory()
    with pytest.raises(CourseFullError):
        svc.enroll(db_session, overflow.id, course.id)


def test_refund_within_window(db_session: Session) -> None:
    student = StudentFactory()
    course = CourseFactory()
    enrollment = svc.enroll(db_session, student.id, course.id)

    now = enrollment.enrolled_at + timedelta(days=3)
    refunded = svc.refund(db_session, enrollment.id, window_days=7, now=now)
    assert refunded.status == EnrollmentStatus.REFUNDED


def test_refund_after_window_blocked(db_session: Session) -> None:
    student = StudentFactory()
    course = CourseFactory()
    enrollment = svc.enroll(db_session, student.id, course.id)

    now = enrollment.enrolled_at + timedelta(days=10)
    with pytest.raises(RefundWindowClosedError):
        svc.refund(db_session, enrollment.id, window_days=7, now=now)


def test_progress_summary_counts_completed(db_session: Session) -> None:
    student = StudentFactory()
    course = CourseFactory()
    lessons = [LessonFactory(course_id=course.id) for _ in range(4)]
    enrollment = svc.enroll(db_session, student.id, course.id)

    svc.mark_lesson_complete(db_session, enrollment.id, lessons[0].id)
    svc.mark_lesson_complete(db_session, enrollment.id, lessons[1].id)
    summary = svc.get_progress_summary(db_session, enrollment.id)

    assert summary["total_lessons"] == 4
    assert summary["completed_lessons"] == 2
    assert summary["percent"] == 50.0
    assert summary["certificate_issued"] is False


def test_mark_lesson_is_idempotent(db_session: Session) -> None:
    student = StudentFactory()
    course = CourseFactory()
    lesson = LessonFactory(course_id=course.id)
    enrollment = svc.enroll(db_session, student.id, course.id)

    p1 = svc.mark_lesson_complete(db_session, enrollment.id, lesson.id)
    p2 = svc.mark_lesson_complete(db_session, enrollment.id, lesson.id)
    assert p1.id == p2.id  # không tạo bản ghi trùng
