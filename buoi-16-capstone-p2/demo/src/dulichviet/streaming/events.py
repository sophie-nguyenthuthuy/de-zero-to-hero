"""Định nghĩa event streaming bằng pydantic v2.

Hai loại event:
  - BookingEvent : đặt phòng real-time (có doanh thu).
  - ClickEvent   : clickstream (xem điểm đến, không doanh thu).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class BaseEvent(BaseModel):
    event_id: str
    event_type: str
    destination_id: str
    channel: Literal["web", "ios", "android"]
    ts: datetime = Field(description="thời điểm phát event (event time)")


class BookingEvent(BaseEvent):
    event_type: Literal["booking"] = "booking"
    amount_vnd: int = Field(gt=0, description="doanh thu đơn (VND, > 0)")
    rooms: int = Field(ge=1)

    @field_validator("amount_vnd")
    @classmethod
    def _amount_reasonable(cls, v: int) -> int:
        if v > 1_000_000_000:
            raise ValueError("amount_vnd vượt ngưỡng hợp lý")
        return v


class ClickEvent(BaseEvent):
    event_type: Literal["click"] = "click"
    page: Literal["home", "search", "detail", "checkout"]


def parse_event(payload: dict) -> BaseEvent:
    """Phân loại & validate một payload thô thành event tương ứng."""
    et = payload.get("event_type")
    if et == "booking":
        return BookingEvent(**payload)
    if et == "click":
        return ClickEvent(**payload)
    raise ValueError(f"event_type không hợp lệ: {et!r}")
