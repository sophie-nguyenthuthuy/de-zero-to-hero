"""Result[T] pattern + cây ngoại lệ (exception hierarchy) cho ETL PhởViệt.

Result[T] cho phép truyền kết quả "thành công / thất bại" mà không cần
ném exception ở từng dòng dữ liệu — rất hợp cho ETL khi muốn cách ly
(quarantine) bản ghi lỗi thay vì làm sập cả pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, TypeVar

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Cây ngoại lệ
# ---------------------------------------------------------------------------
class ETLError(Exception):
    """Lỗi gốc của toàn bộ pipeline ETL."""


class ExtractError(ETLError):
    """Lỗi khi trích xuất dữ liệu (file hỏng, không đọc được, sai định dạng)."""


class TransformError(ETLError):
    """Lỗi khi biến đổi dữ liệu ở mức nghiêm trọng (không cứu được)."""


class ValidationError(ETLError):
    """Một bản ghi không vượt qua validate — bị cách ly (quarantine)."""


class LoadError(ETLError):
    """Lỗi khi ghi dữ liệu ra đích (Parquet / report)."""


# ---------------------------------------------------------------------------
# Result[T]
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Result(Generic[T]):
    """Bọc kết quả thành công (``value``) hoặc thất bại (``error``).

    Dùng các factory ``Result.ok`` / ``Result.fail`` thay vì gọi trực tiếp.
    """

    _value: T | None = None
    error: str | None = None
    is_ok: bool = True

    @classmethod
    def ok(cls, value: T) -> Result[T]:
        return cls(_value=value, error=None, is_ok=True)

    @classmethod
    def fail(cls, error: str) -> Result[T]:
        return cls(_value=None, error=error, is_ok=False)

    @property
    def is_err(self) -> bool:
        return not self.is_ok

    def unwrap(self) -> T:
        """Lấy giá trị; ném :class:`ETLError` nếu là kết quả thất bại."""
        if not self.is_ok or self._value is None:
            raise ETLError(self.error or "Result rỗng không có giá trị")
        return self._value


@dataclass(slots=True)
class RejectedRow:
    """Một dòng bị từ chối kèm lý do, phục vụ quarantine & báo cáo."""

    reason: str
    raw: dict[str, object] = field(default_factory=dict)
