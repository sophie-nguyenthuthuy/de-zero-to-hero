"""ORM models cho nền tảng HọcMãi.

Thực thể: Student (học viên), Course (khoá học), Lesson (bài học),
Enrollment (ghi danh), Progress (tiến độ), Payment (thanh toán VND).
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EnrollmentStatus(StrEnum):
    """Trạng thái ghi danh."""

    ACTIVE = "active"
    REFUNDED = "refunded"
    COMPLETED = "completed"


class Student(Base):
    """Học viên."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    enrollments: Mapped[list[Enrollment]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class Course(Base):
    """Khoá học (vd: Lập trình Python, Tiếng Anh giao tiếp, Luyện thi IELTS)."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    price_vnd: Mapped[int] = mapped_column(Integer, nullable=False)  # giá VND
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    lessons: Mapped[list[Lesson]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    enrollments: Mapped[list[Enrollment]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class Lesson(Base):
    """Bài học thuộc 1 khoá học."""

    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    course: Mapped[Course] = relationship(back_populates="lessons")


class Enrollment(Base):
    """Ghi danh: 1 học viên vào 1 khoá học. Không cho trùng (ràng buộc unique)."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_student_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False)
    status: Mapped[EnrollmentStatus] = mapped_column(
        Enum(EnrollmentStatus, name="enrollment_status"),
        default=EnrollmentStatus.ACTIVE,
        nullable=False,
    )
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    student: Mapped[Student] = relationship(back_populates="enrollments")
    course: Mapped[Course] = relationship(back_populates="enrollments")
    progress_items: Mapped[list[Progress]] = relationship(
        back_populates="enrollment", cascade="all, delete-orphan"
    )
    payment: Mapped[Payment | None] = relationship(
        back_populates="enrollment", cascade="all, delete-orphan", uselist=False
    )


class Progress(Base):
    """Tiến độ: đánh dấu 1 bài học đã hoàn thành trong 1 lần ghi danh."""

    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("enrollment_id", "lesson_id", name="uq_enrollment_lesson"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), nullable=False)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    enrollment: Mapped[Enrollment] = relationship(back_populates="progress_items")


class Payment(Base):
    """Thanh toán VND cho 1 lần ghi danh."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(
        ForeignKey("enrollments.id"), unique=True, nullable=False
    )
    amount_vnd: Mapped[int] = mapped_column(Numeric(12, 0), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    enrollment: Mapped[Enrollment] = relationship(back_populates="payment")
