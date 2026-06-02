"""Router: khoá học, bài học, học viên."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Course, Lesson, Student
from app.schemas import (
    CourseCreate,
    CourseRead,
    LessonCreate,
    LessonRead,
    StudentCreate,
    StudentRead,
)

router = APIRouter(tags=["courses"])


@router.post("/students", response_model=StudentRead, status_code=201)
def create_student(payload: StudentCreate, db: Session = Depends(get_db)) -> Student:
    student = Student(full_name=payload.full_name, email=payload.email)
    db.add(student)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email đã tồn tại."
        ) from exc
    db.refresh(student)
    return student


@router.post("/courses", response_model=CourseRead, status_code=201)
def create_course(payload: CourseCreate, db: Session = Depends(get_db)) -> Course:
    course = Course(
        title=payload.title,
        price_vnd=payload.price_vnd,
        capacity=payload.capacity,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@router.post("/courses/{course_id}/lessons", response_model=LessonRead, status_code=201)
def add_lesson(course_id: int, payload: LessonCreate, db: Session = Depends(get_db)) -> Lesson:
    if db.get(Course, course_id) is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khoá học.")
    lesson = Lesson(
        course_id=course_id,
        title=payload.title,
        order_index=payload.order_index,
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return lesson


@router.get("/courses/{course_id}", response_model=CourseRead)
def get_course(course_id: int, db: Session = Depends(get_db)) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khoá học.")
    return course
