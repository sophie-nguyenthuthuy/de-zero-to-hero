"""Pydantic v2 schemas (request/response DTO)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import EnrollmentStatus


# ---------- Student ----------
class StudentCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr


class StudentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str


# ---------- Course ----------
class CourseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    price_vnd: int = Field(ge=0)
    capacity: int = Field(default=50, ge=1)


class LessonCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    order_index: int = 0


class LessonRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    order_index: int


class CourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    price_vnd: int
    capacity: int


# ---------- Enrollment ----------
class EnrollmentCreate(BaseModel):
    student_id: int
    course_id: int


class EnrollmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    course_id: int
    status: EnrollmentStatus
    enrolled_at: datetime


# ---------- Progress ----------
class ProgressMark(BaseModel):
    lesson_id: int


class ProgressSummary(BaseModel):
    enrollment_id: int
    total_lessons: int
    completed_lessons: int
    percent: float
    certificate_issued: bool
