"""Producer mô phỏng ứng dụng XeÔm: tạo trip mới và chuyển trạng thái
trong Postgres. Debezium sẽ bắt thay đổi qua logical decoding.

LƯU Ý: KHÔNG ghi trực tiếp vào Kafka — ta ghi vào DB, để CDC làm việc bắt
sự kiện. Đây chính là điểm mấu chốt của Change Data Capture.

`simulate_lifecycle()` là PURE (sinh danh sách câu lệnh) nên test được mà
không cần DB; `run()` mới thực sự kết nối psycopg2.
"""

from __future__ import annotations

import random
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from loguru import logger

from .config import AppConfig, load_config
from .models import TripStatus

QUANS = [
    "Quận 1",
    "Quận 3",
    "Quận 5",
    "Quận 7",
    "Bình Thạnh",
    "Gò Vấp",
    "Thủ Đức",
    "Tân Bình",
]

# Vòng đời hợp lệ của 1 chuyến (happy path + huỷ).
HAPPY_PATH = [
    TripStatus.CREATED,
    TripStatus.ACCEPTED,
    TripStatus.ONGOING,
    TripStatus.COMPLETED,
]
CANCEL_PATH = [TripStatus.CREATED, TripStatus.CANCELLED]


@dataclass(frozen=True)
class SqlOp:
    """Một thao tác SQL sinh ra (để test thuần, không cần DB)."""

    sql: str
    params: tuple


def simulate_lifecycle(
    trip_id: int,
    driver_id: int,
    rider_id: int,
    *,
    cancel: bool = False,
    rng: random.Random | None = None,
) -> list[SqlOp]:
    """Sinh danh sách SqlOp cho 1 chuyến: INSERT rồi các UPDATE trạng thái.

    Deterministic khi truyền `rng` cố định seed -> dễ test.
    """
    rng = rng or random.Random(trip_id)
    pickup = rng.choice(QUANS)
    dropoff = rng.choice(QUANS)
    distance = round(rng.uniform(1.5, 18.0), 1)
    fare = 12000 + int(distance * rng.choice([4500, 5000, 5500]))
    path = CANCEL_PATH if cancel else HAPPY_PATH

    ops: list[SqlOp] = []
    ops.append(
        SqlOp(
            sql=(
                "INSERT INTO trips (trip_id, driver_id, rider_id, status, "
                "pickup_quan, dropoff_quan, fare_vnd, distance_km) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
            ),
            params=(
                trip_id,
                driver_id,
                rider_id,
                path[0].value,
                pickup,
                dropoff,
                fare,
                distance,
            ),
        )
    )
    for status in path[1:]:
        ops.append(
            SqlOp(
                sql="UPDATE trips SET status=%s, updated_at=now() WHERE trip_id=%s",
                params=(status.value, trip_id),
            )
        )
    return ops


def simulate_batch(
    n_trips: int, *, start_id: int = 1, cancel_ratio: float = 0.2, seed: int = 42
) -> list[SqlOp]:
    """Sinh batch nhiều chuyến (pure)."""
    rng = random.Random(seed)
    ops: list[SqlOp] = []
    for i in range(n_trips):
        tid = start_id + i
        cancel = rng.random() < cancel_ratio
        driver_id = rng.randint(1, 5)
        rider_id = rng.randint(1, 5)
        ops.extend(simulate_lifecycle(tid, driver_id, rider_id, cancel=cancel, rng=rng))
    return ops


def run(
    cfg: AppConfig | None = None,
    n_trips: int = 10,
    *,
    delay_s: float = 0.5,
    ops: Sequence[SqlOp] | None = None,
) -> None:
    """Thực thi các SqlOp vào Postgres. Chỉ chạy khi có DB."""
    import psycopg2  # lazy import

    cfg = cfg or load_config()
    ops = list(ops) if ops is not None else simulate_batch(n_trips)
    conn = psycopg2.connect(cfg.pg.dsn)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            for op in ops:
                cur.execute(op.sql, op.params)
                logger.info("DB <- {} {}", op.sql.split()[0], op.params[:2])
                if delay_s:
                    time.sleep(delay_s)
    finally:
        conn.close()
    logger.info("Đã phát {} thao tác vào Postgres", len(ops))


def count_ops(ops: Iterable[SqlOp]) -> dict[str, int]:
    """Đếm INSERT/UPDATE (tiện cho test)."""
    counts = {"INSERT": 0, "UPDATE": 0}
    for op in ops:
        verb = op.sql.strip().split()[0].upper()
        counts[verb] = counts.get(verb, 0) + 1
    return counts


if __name__ == "__main__":  # pragma: no cover
    run()
