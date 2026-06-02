"""Router: tiến độ học & chứng chỉ."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import ProgressMark, ProgressSummary
from app.services import enroll_service
from app.services.exceptions import DomainError

router = APIRouter(tags=["progress"])


@router.post(
    "/enrollments/{enrollment_id}/progress",
    response_model=ProgressSummary,
    status_code=201,
)
def mark_progress(
    enrollment_id: int, payload: ProgressMark, db: Session = Depends(get_db)
) -> ProgressSummary:
    try:
        enroll_service.mark_lesson_complete(db, enrollment_id, payload.lesson_id)
        summary = enroll_service.get_progress_summary(db, enrollment_id)
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return ProgressSummary(**summary)


@router.get("/enrollments/{enrollment_id}/progress", response_model=ProgressSummary)
def get_progress(enrollment_id: int, db: Session = Depends(get_db)) -> ProgressSummary:
    try:
        summary = enroll_service.get_progress_summary(db, enrollment_id)
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return ProgressSummary(**summary)
