"""Exception nghiệp vụ - map sang HTTP code ở tầng router."""

from __future__ import annotations


class DomainError(Exception):
    """Lỗi nghiệp vụ gốc."""

    status_code: int = 400


class AlreadyEnrolledError(DomainError):
    """Học viên đã ghi danh khoá này rồi (cấm trùng)."""

    status_code = 409


class CourseFullError(DomainError):
    """Khoá học đã hết chỗ (vượt capacity)."""

    status_code = 409


class RefundWindowClosedError(DomainError):
    """Đã quá cửa sổ hoàn tiền."""

    status_code = 422


class NotFoundError(DomainError):
    """Không tìm thấy tài nguyên."""

    status_code = 404
