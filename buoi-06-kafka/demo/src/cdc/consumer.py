"""Consumer CDC: đọc topic `trips`, dựng materialized view `trip_summary`
và doanh thu (revenue) hoàn thành theo quận pickup.

THIẾT KẾ:
- `TripMaterializer` là PURE — chỉ nhận list[TripEvent], không đụng Kafka.
  Nhờ vậy logic gom nhóm test được mà không cần cluster (xem tests/).
- `run_consumer()` mới là phần I/O: dùng confluent-kafka, consumer group,
  manual commit, tombstone handling, dead-letter trên message lỗi parse.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from .config import AppConfig, load_config
from .models import (
    DebeziumParseError,
    Op,
    TripEvent,
    TripStatus,
    parse_envelope,
)


@dataclass
class TripState:
    """Trạng thái hiện tại của 1 trip trong materialized view."""

    trip_id: int
    status: TripStatus
    driver_id: int | None = None
    rider_id: int | None = None
    pickup_quan: str | None = None
    dropoff_quan: str | None = None
    fare_vnd: int = 0
    distance_km: float = 0.0
    deleted: bool = False


@dataclass
class MaterializedView:
    """Kết quả materialize: bảng trip_summary + doanh thu theo quận."""

    trips: dict[int, TripState] = field(default_factory=dict)
    revenue_by_quan: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    completed_count: int = 0
    cancelled_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "trip_summary": {
                tid: {
                    "status": s.status.value,
                    "fare_vnd": s.fare_vnd,
                    "pickup_quan": s.pickup_quan,
                }
                for tid, s in self.trips.items()
                if not s.deleted
            },
            "revenue_by_quan": dict(self.revenue_by_quan),
            "completed_count": self.completed_count,
            "cancelled_count": self.cancelled_count,
        }


class TripMaterializer:
    """Áp các sự kiện CDC để dựng view. Hoàn toàn deterministic & pure.

    Quy tắc map op -> view:
      - c (insert) / r (snapshot): tạo TripState mới.
      - u (update): cập nhật trạng thái; khi chuyển sang COMPLETED thì
        CỘNG fare vào revenue_by_quan (chỉ cộng đúng 1 lần nhờ cờ).
      - d (delete) + tombstone: đánh dấu deleted, gỡ khỏi summary.
    """

    def __init__(self) -> None:
        self.view = MaterializedView()
        self._counted_revenue: set[int] = set()
        self._counted_cancelled: set[int] = set()

    def apply(self, event: TripEvent) -> None:
        if event.op in (Op.CREATE, Op.READ):
            self._upsert(event)
        elif event.op == Op.UPDATE:
            self._upsert(event)
        elif event.op == Op.DELETE:
            self._delete(event)

    def apply_all(self, events: Iterable[TripEvent]) -> MaterializedView:
        for ev in events:
            self.apply(ev)
        return self.view

    def _upsert(self, event: TripEvent) -> None:
        row = event.after
        if row is None:
            return
        state = self.view.trips.get(row.trip_id)
        if state is None:
            state = TripState(trip_id=row.trip_id, status=row.status)
            self.view.trips[row.trip_id] = state
        state.status = row.status
        state.driver_id = row.driver_id
        state.rider_id = row.rider_id
        state.pickup_quan = row.pickup_quan
        state.dropoff_quan = row.dropoff_quan
        state.fare_vnd = row.fare_vnd
        state.distance_km = row.distance_km
        state.deleted = False

        # Đếm chuyển trạng thái terminal đúng 1 lần.
        if row.status == TripStatus.COMPLETED and row.trip_id not in self._counted_revenue:
            quan = row.pickup_quan or "UNKNOWN"
            self.view.revenue_by_quan[quan] += row.fare_vnd
            self.view.completed_count += 1
            self._counted_revenue.add(row.trip_id)
        elif row.status == TripStatus.CANCELLED and row.trip_id not in self._counted_cancelled:
            self.view.cancelled_count += 1
            self._counted_cancelled.add(row.trip_id)

    def _delete(self, event: TripEvent) -> None:
        tid = event.trip_id
        if tid is None:
            return
        state = self.view.trips.get(tid)
        if state is not None:
            state.deleted = True


# --------------------------------------------------------------------------- #
# Phần I/O (cần Kafka). Import confluent_kafka lazily để test không phụ thuộc.
# --------------------------------------------------------------------------- #
def run_consumer(cfg: AppConfig | None = None, max_messages: int | None = None) -> None:
    """Vòng lặp consume thực tế. Chỉ chạy khi có cluster."""
    from confluent_kafka import Consumer, KafkaError, Producer  # lazy import

    cfg = cfg or load_config()
    consumer = Consumer(
        {
            "bootstrap.servers": cfg.kafka.bootstrap_servers,
            "group.id": cfg.kafka.group_id,
            "auto.offset.reset": cfg.kafka.auto_offset_reset,
            "enable.auto.commit": False,  # manual commit -> at-least-once
        }
    )
    dlq = Producer({"bootstrap.servers": cfg.kafka.bootstrap_servers})
    consumer.subscribe([cfg.kafka.trips_topic])
    materializer = TripMaterializer()
    seen = 0
    logger.info("Bắt đầu consume topic {}", cfg.kafka.trips_topic)
    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                logger.error("Lỗi Kafka: {}", msg.error())
                continue
            _handle_message(msg, materializer, dlq, cfg)
            consumer.commit(msg, asynchronous=False)  # commit thủ công
            seen += 1
            if max_messages is not None and seen >= max_messages:
                break
    finally:
        consumer.close()
        dlq.flush(5)
        logger.info("View cuối: {}", materializer.view.as_dict())


def _handle_message(msg: Any, materializer: TripMaterializer, dlq: Any, cfg: AppConfig) -> None:
    raw = msg.value()
    if raw is None:  # tombstone Kafka (value=null) sau delete
        key = msg.key()
        logger.debug("Tombstone cho key={}", key)
        return
    try:
        event = parse_envelope(json.loads(raw))
    except (json.JSONDecodeError, DebeziumParseError) as exc:
        logger.warning("Parse lỗi -> DLQ: {}", exc)
        dlq.produce(cfg.kafka.dlq_topic, key=msg.key(), value=raw)
        return
    materializer.apply(event)


def parse_messages(raw_messages: Iterable[str]) -> tuple[MaterializedView, list[str]]:
    """Tiện ích pure cho test/CLI: parse list JSON string -> view + danh sách DLQ."""
    materializer = TripMaterializer()
    dead_letters: list[str] = []
    for raw in raw_messages:
        try:
            event = parse_envelope(json.loads(raw))
        except (json.JSONDecodeError, DebeziumParseError):
            dead_letters.append(raw)
            continue
        materializer.apply(event)
    return materializer.view, dead_letters


if __name__ == "__main__":  # pragma: no cover
    run_consumer()
