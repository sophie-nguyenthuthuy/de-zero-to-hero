"""Mô hình dữ liệu cho stream cảm biến nông trại (pydantic).

`SensorReading`  : một lần đọc cảm biến (event-time).
`Alert`          : cảnh báo do windowing/alert-rule sinh ra.

Identifiers tiếng Anh, docstring/comment tiếng Việt theo house style.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class Metric(str, Enum):
    """Các loại chỉ số cảm biến đo được trên nông trại."""

    NHIET_DO = "nhiet_do"  # nhiệt độ không khí (°C)
    DO_AM_DAT = "do_am_dat"  # độ ẩm đất (%)
    DO_AM_KK = "do_am_kk"  # độ ẩm không khí (%)
    PH = "ph"  # độ pH của đất
    ANH_SANG = "anh_sang"  # cường độ ánh sáng (lux)


class AlertKind(str, Enum):
    """Phân loại cảnh báo."""

    LOW_THRESHOLD = "low_threshold"  # giá trị xuống dưới ngưỡng (vd: độ ẩm đất thấp -> tưới)
    HIGH_THRESHOLD = "high_threshold"  # giá trị vượt ngưỡng tức thời
    SUSTAINED_HIGH = "sustained_high"  # vượt ngưỡng KÉO DÀI (keyed-state / CEP)


def _to_epoch_ms(value: int | float | str | datetime) -> int:
    """Chuẩn hoá event_time về epoch milliseconds (UTC)."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return int(value.timestamp() * 1000)
    if isinstance(value, str):
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1000)
    # int/float: chỉ số trong dải epoch-seconds (~1e9..1e12) mới nhân 1000;
    # giá trị nhỏ (offset ms tương đối) hoặc đã là epoch-ms (>=1e12) giữ nguyên.
    v = float(value)
    return int(v * 1000) if 1e9 <= v < 1e12 else int(v)


class SensorReading(BaseModel):
    """Một sự kiện đọc cảm biến.

    `event_time_ms` là *event time* (thời điểm cảm biến đo), KHÔNG phải
    processing time (thời điểm Flink xử lý). Đây là trục thời gian dùng cho
    window + watermark.
    """

    device_id: str
    farm: str  # khu vực: "Đà Lạt", "Lâm Đồng", ...
    metric: Metric
    value: float
    event_time_ms: int = Field(..., description="event time, epoch milliseconds (UTC)")

    @field_validator("event_time_ms", mode="before")
    @classmethod
    def _coerce_time(cls, v: object) -> int:
        return _to_epoch_ms(v)  # type: ignore[arg-type]

    @property
    def event_time(self) -> datetime:
        return datetime.fromtimestamp(self.event_time_ms / 1000, tz=timezone.utc)

    def key(self) -> tuple[str, str]:
        """Khoá keyed-state / group-by: (farm, metric)."""
        return (self.farm, self.metric.value)


class Alert(BaseModel):
    """Cảnh báo sinh ra từ aggregation hoặc rule kéo dài."""

    kind: AlertKind
    farm: str
    metric: Metric
    window_start_ms: int
    window_end_ms: int
    observed: float  # giá trị quan sát (trung bình window hoặc giá trị vi phạm)
    threshold: float
    message: str  # mô tả tiếng Việt cho người nông dân

    def __str__(self) -> str:  # pragma: no cover - chỉ để in đẹp
        return (
            f"[{self.kind.value}] {self.farm}/{self.metric.value} "
            f"obs={self.observed:.2f} thr={self.threshold:.2f} :: {self.message}"
        )
