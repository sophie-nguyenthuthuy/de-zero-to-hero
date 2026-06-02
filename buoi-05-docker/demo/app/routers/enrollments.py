"""Router: ghi danh & hoàn tiền."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.schemas import EnrollmentCreate, EnrollmentRead
from app.services import enroll_service
from app.services.exceptions import DomainError

router = APIRouter(tags=["enrollments"])


@router.post("/enrollments", response_model=EnrollmentRead, status_code=201)
def create_enrollment(payload: EnrollmentCreate, db: Session = Depends(get_db)) -> EnrollmentRead:
    try:
        enrollment = enroll_service.enroll(
            db, student_id=payload.student_id, course_id=payload.course_id
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return EnrollmentRead.model_validate(enrollment)


@router.post("/enrollments/{enrollment_id}/refund", response_model=EnrollmentRead)
def refund_enrollment(enrollment_id: int, db: Session = Depends(get_db)) -> EnrollmentRead:
    settings = get_settings()
    try:
        enrollment = enroll_service.refund(
            db, enrollment_id, window_days=settings.refund_window_days
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return EnrollmentRead.model_validate(enrollment)
