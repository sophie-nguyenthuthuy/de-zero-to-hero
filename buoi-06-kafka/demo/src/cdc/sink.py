"""Sink: ghi aggregate dẫn xuất ra (1) bảng Postgres `trip_summary` /
`revenue_by_quan`, hoặc (2) file Parquet.

Phần tạo "rows" là PURE (test được); phần ghi DB/Parquet mới cần I/O.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from loguru import logger

from .consumer import MaterializedView


@dataclass(frozen=True)
class RevenueRow:
    quan: str
    revenue_vnd: int


def view_to_revenue_rows(view: MaterializedView) -> list[RevenueRow]:
    """Chuyển revenue_by_quan thành list row đã sắp xếp (deterministic)."""
    return [RevenueRow(quan=q, revenue_vnd=v) for q, v in sorted(view.revenue_by_quan.items())]


def view_to_summary_rows(view: MaterializedView) -> list[dict[str, Any]]:
    """Chuyển trip_summary thành list dict để upsert vào sink."""
    rows: list[dict[str, Any]] = []
    for tid, state in sorted(view.trips.items()):
        if state.deleted:
            continue
        rows.append(
            {
                "trip_id": tid,
                "status": state.status.value,
                "driver_id": state.driver_id,
                "rider_id": state.rider_id,
                "pickup_quan": state.pickup_quan,
                "fare_vnd": state.fare_vnd,
                "distance_km": state.distance_km,
            }
        )
    return rows


def write_revenue_to_postgres(view: MaterializedView, dsn: str) -> int:
    """Upsert doanh thu theo quận vào bảng sink. Trả về số dòng ghi."""
    import psycopg2  # lazy import

    rows = view_to_revenue_rows(view)
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            for r in rows:
                cur.execute(
                    "INSERT INTO revenue_by_quan (quan, revenue_vnd) VALUES (%s,%s) "
                    "ON CONFLICT (quan) DO UPDATE SET revenue_vnd = EXCLUDED.revenue_vnd",
                    (r.quan, r.revenue_vnd),
                )
    finally:
        conn.close()
    logger.info("Ghi {} dòng revenue vào sink", len(rows))
    return len(rows)


def write_summary_to_parquet(view: MaterializedView, path: str) -> int:
    """Ghi trip_summary ra Parquet. Cần pyarrow (optional)."""
    import pyarrow as pa  # lazy import
    import pyarrow.parquet as pq

    rows = view_to_summary_rows(view)
    if not rows:
        logger.warning("Không có dòng nào để ghi Parquet")
        return 0
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path)
    logger.info("Ghi {} dòng trip_summary -> {}", len(rows), path)
    return len(rows)
