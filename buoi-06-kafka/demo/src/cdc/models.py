"""Models phân tích Debezium envelope -> TripEvent (thuần, không cần Kafka).

Debezium envelope (op = c/u/d/r) có dạng:
{
  "schema": {...},
  "payload": {
    "before": {...} | null,
    "after":  {...} | null,
    "source": {"table": "trips", "lsn": 123, "ts_ms": ...},
    "op": "c" | "u" | "d" | "r",
    "ts_ms": 1700000000000
  }
}

Nếu dùng transform `ExtractNewRecordState` (unwrap) thì message phẳng hơn,
nhưng ở demo này ta GIỮ envelope đầy đủ ở topic `trips` để dạy cách đọc
before/after. Parser dưới đây chấp nhận CẢ HAI dạng.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class TripStatus(str, Enum):
    CREATED = "CREATED"
    ACCEPTED = "ACCEPTED"
    ONGOING = "ONGOING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Op(str, Enum):
    """Toán tử CDC của Debezium."""

    CREATE = "c"  # INSERT
    UPDATE = "u"  # UPDATE
    DELETE = "d"  # DELETE
    READ = "r"  # snapshot ban đầu


class TripRow(BaseModel):
    """Một dòng bảng `trips` (before hoặc after)."""

    trip_id: int
    driver_id: int | None = None
    rider_id: int | None = None
    status: TripStatus
    pickup_quan: str | None = Field(default=None, alias="pickup_quan")
    dropoff_quan: str | None = Field(default=None, alias="dropoff_quan")
    fare_vnd: int = 0
    distance_km: float = 0.0

    model_config = {"populate_by_name": True, "extra": "ignore"}

    @field_validator("fare_vnd", mode="before")
    @classmethod
    def _coerce_fare(cls, v: Any) -> int:
        if v is None:
            return 0
        if isinstance(v, Decimal):
            return int(v)
        return int(v)

    @field_validator("distance_km", mode="before")
    @classmethod
    def _coerce_distance(cls, v: Any) -> float:
        if v is None:
            return 0.0
        return float(v)


class TripEvent(BaseModel):
    """Sự kiện CDC đã chuẩn hoá: op + before + after + thời điểm."""

    op: Op
    before: TripRow | None = None
    after: TripRow | None = None
    source_table: str = "trips"
    ts_ms: int = 0

    @property
    def trip_id(self) -> int | None:
        row = self.after or self.before
        return row.trip_id if row else None

    @property
    def is_tombstone(self) -> bool:
        return self.op == Op.DELETE and self.after is None

    @property
    def ts(self) -> datetime:
        return datetime.fromtimestamp(self.ts_ms / 1000, tz=timezone.utc)


class DebeziumParseError(ValueError):
    """Lỗi parse envelope -> đẩy vào dead-letter queue."""


def parse_envelope(message: dict[str, Any]) -> TripEvent:
    """Parse 1 message Debezium (dict đã decode JSON) thành TripEvent.

    Chấp nhận:
      - Envelope đầy đủ: {"payload": {"op", "before", "after", "source", "ts_ms"}}
      - Envelope không bọc "schema": {"op", "before", "after", ...}
      - Bản unwrap (ExtractNewRecordState): dòng phẳng + "__op" / "__deleted".

    Raise DebeziumParseError nếu không nhận diện được.
    """
    if not isinstance(message, dict):
        raise DebeziumParseError(f"Message không phải dict: {type(message)!r}")

    payload = message.get("payload", message)
    if not isinstance(payload, dict):
        raise DebeziumParseError("payload không hợp lệ")

    # Dạng unwrap (phẳng): có '__op' hoặc 'status' ở cấp cao nhất và không có 'op' envelope.
    if "op" not in payload and ("__op" in payload or "status" in payload):
        return _parse_unwrapped(payload)

    raw_op = payload.get("op")
    if raw_op is None:
        raise DebeziumParseError("Thiếu trường 'op' trong payload")
    try:
        op = Op(raw_op)
    except ValueError as exc:
        raise DebeziumParseError(f"op không hợp lệ: {raw_op!r}") from exc

    source = payload.get("source") or {}
    source_table = source.get("table", "trips")
    ts_ms = int(payload.get("ts_ms") or 0)

    before = _row_or_none(payload.get("before"))
    after = _row_or_none(payload.get("after"))

    if op in (Op.CREATE, Op.READ) and after is None:
        raise DebeziumParseError("op=c/r nhưng 'after' rỗng")
    if op == Op.UPDATE and after is None:
        raise DebeziumParseError("op=u nhưng 'after' rỗng")

    return TripEvent(op=op, before=before, after=after, source_table=source_table, ts_ms=ts_ms)


def _parse_unwrapped(payload: dict[str, Any]) -> TripEvent:
    deleted = str(payload.get("__deleted", "false")).lower() == "true"
    raw_op = payload.get("__op", "d" if deleted else "c")
    op = Op(raw_op) if raw_op in {o.value for o in Op} else Op.CREATE
    ts_ms = int(payload.get("__ts_ms") or payload.get("ts_ms") or 0)
    row = _row_or_none(payload)
    if deleted or op == Op.DELETE:
        return TripEvent(op=Op.DELETE, before=row, after=None, ts_ms=ts_ms)
    return TripEvent(op=op, before=None, after=row, ts_ms=ts_ms)


def _row_or_none(raw: Any) -> TripRow | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise DebeziumParseError(f"row không phải dict: {type(raw)!r}")
    try:
        return TripRow.model_validate(raw)
    except Exception as exc:  # pydantic ValidationError -> DLQ
        raise DebeziumParseError(f"Không validate được row: {exc}") from exc
