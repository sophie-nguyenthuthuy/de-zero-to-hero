"""Logic nghiệp vụ ghi danh & hoàn tiền & tính tiến độ.

Các hàm "pure rule" bên dưới KHÔNG chạm DB -> unit-test bằng mock dễ dàng.
Các hàm dùng `Session` là tầng phối hợp (orchestration) cho integration/e2e.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Course,
    Enrollment,
    EnrollmentStatus,
    Lesson,
    Payment,
    Progress,
)
from app.services.exceptions import (
    AlreadyEnrolledError,
    CourseFullError,
    NotFoundError,
    RefundWindowClosedError,
)

# ----------------------------------------------------------------------------
# PURE RULES — không phụ thuộc DB, là "ngôi sao" của tầng unit test.
# ----------------------------------------------------------------------------


def check_capacity(active_count: int, capacity: int) -> None:
    """Báo lỗi nếu số ghi danh đang active đã đạt/ vượt sức chứa."""
    if active_count >= capacity:
        raise CourseFullError(f"Khoá học đã đầy: {active_count}/{capacity} chỗ.")


def check_not_duplicate(already_enrolled: bool) -> None:
    """Báo lỗi nếu học viên đã ghi danh khoá này."""
    if already_enrolled:
        raise AlreadyEnrolledError("Học viên đã ghi danh khoá học này.")


def is_within_refund_window(enrolled_at: datetime, now: datetime, window_days: int) -> bool:
    """True nếu `now` vẫn nằm trong cửa sổ hoàn tiền kể từ `enrolled_at`."""
    deadline = enrolled_at + timedelta(days=window_days)
    return now <= deadline


def check_refund_allowed(enrolled_at: datetime, now: datetime, window_days: int) -> None:
    """Báo lỗi nếu đã quá hạn hoàn tiền."""
    if not is_within_refund_window(enrolled_at, now, window_days):
        raise RefundWindowClosedError(f"Đã quá cửa sổ hoàn tiền ({window_days} ngày).")


def progress_percent(total_lessons: int, completed_lessons: int) -> float:
    """Tính % tiến độ, làm tròn 2 chữ số. 0 bài học -> 0.0%."""
    if total_lessons <= 0:
        return 0.0
    pct = (completed_lessons / total_lessons) * 100
    return round(pct, 2)


def is_certificate_eligible(total_lessons: int, completed_lessons: int) -> bool:
    """Đủ điều kiện cấp chứng chỉ khi hoàn thành 100% (và có >=1 bài)."""
    return total_lessons > 0 and completed_lessons >= total_lessons


# ----------------------------------------------------------------------------
# ORCHESTRATION — dùng Session thật (integration / e2e).
# ----------------------------------------------------------------------------


def _active_count(db: Session, course_id: int) -> int:
    stmt = select(func.count(Enrollment.id)).where(
        Enrollment.course_id == course_id,
        Enrollment.status == EnrollmentStatus.ACTIVE,
    )
    return int(db.execute(stmt).scalar_one())


def _already_enrolled(db: Session, student_id: int, course_id: int) -> bool:
    stmt = select(Enrollment.id).where(
        Enrollment.student_id == student_id,
        Enrollment.course_id == course_id,
        Enrollment.status != EnrollmentStatus.REFUNDED,
    )
    return db.execute(stmt).first() is not None


def enroll(db: Session, student_id: int, course_id: int) -> Enrollment:
    """Ghi danh học viên vào khoá học, áp dụng các rule + tạo Payment."""
    course = db.get(Course, course_id)
    if course is None:
        raise NotFoundError("Không tìm thấy khoá học.")

    check_not_duplicate(_already_enrolled(db, student_id, course_id))
    check_capacity(_active_count(db, course_id), course.capacity)

    enrollment = Enrollment(
        student_id=student_id,
        course_id=course_id,
        status=EnrollmentStatus.ACTIVE,
    )
    db.add(enrollment)
    db.flush()  # lấy enrollment.id

    db.add(Payment(enrollment_id=enrollment.id, amount_vnd=course.price_vnd))
    db.commit()
    db.refresh(enrollment)
    return enrollment


def refund(db: Session, enrollment_id: int, window_days: int, now=None) -> Enrollment:
    """Hoàn tiền nếu còn trong cửa sổ; chuyển trạng thái sang REFUNDED."""
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise NotFoundError("Không tìm thấy lượt ghi danh.")

    now = now or datetime.now(UTC)
    check_refund_allowed(enrollment.enrolled_at, now, window_days)

    enrollment.status = EnrollmentStatus.REFUNDED
    db.commit()
    db.refresh(enrollment)
    return enrollment


def mark_lesson_complete(db: Session, enrollment_id: int, lesson_id: int) -> Progress:
    """Đánh dấu hoàn thành 1 bài học (idempotent qua unique constraint)."""
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise NotFoundError("Không tìm thấy lượt ghi danh.")
    if db.get(Lesson, lesson_id) is None:
        raise NotFoundError("Không tìm thấy bài học.")

    existing = db.execute(
        select(Progress).where(
            Progress.enrollment_id == enrollment_id,
            Progress.lesson_id == lesson_id,
        )
    ).scalar_one_or_none()
    if existing:
        return existing

    item = Progress(enrollment_id=enrollment_id, lesson_id=lesson_id, completed=True)
    db.add(item)

    # Nếu hoàn thành hết -> đánh dấu COMPLETED.
    db.flush()
    total = int(
        db.execute(
            select(func.count(Lesson.id)).where(Lesson.course_id == enrollment.course_id)
        ).scalar_one()
    )
    done = int(
        db.execute(
            select(func.count(Progress.id)).where(
                Progress.enrollment_id == enrollment_id,
                Progress.completed.is_(True),
            )
        ).scalar_one()
    )
    if is_certificate_eligible(total, done):
        enrollment.status = EnrollmentStatus.COMPLETED

    db.commit()
    db.refresh(item)
    return item


def get_progress_summary(db: Session, enrollment_id: int) -> dict:
    """Tổng hợp tiến độ + cờ chứng chỉ cho 1 lượt ghi danh."""
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise NotFoundError("Không tìm thấy lượt ghi danh.")

    total = int(
        db.execute(
            select(func.count(Lesson.id)).where(Lesson.course_id == enrollment.course_id)
        ).scalar_one()
    )
    done = int(
        db.execute(
            select(func.count(Progress.id)).where(
                Progress.enrollment_id == enrollment_id,
                Progress.completed.is_(True),
            )
        ).scalar_one()
    )
    return {
        "enrollment_id": enrollment_id,
        "total_lessons": total,
        "completed_lessons": done,
        "percent": progress_percent(total, done),
        "certificate_issued": is_certificate_eligible(total, done),
    }
