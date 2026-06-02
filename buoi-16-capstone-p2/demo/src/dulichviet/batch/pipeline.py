"""Pipeline batch bronze -> silver -> gold trên DuckDB, rồi export marts parquet.

Kiến trúc medallion:
  bronze: nạp thô từ CSV (giữ nguyên, kể cả bản ghi bẩn).
  silver: làm sạch + chuẩn hoá (lọc amount<=0, nights<=0, join điểm đến).
  gold:   marts tổng hợp (KPI theo điểm đến, doanh thu theo ngày, theo kênh).

Marts xuất ra parquet để lớp serving (FastAPI) đọc độc lập với DuckDB.
"""

from __future__ import annotations

import duckdb
from loguru import logger

from dulichviet import config


def connect() -> duckdb.DuckDBPyConnection:
    config.ensure_dirs()
    return duckdb.connect(str(config.DUCKDB_PATH))


def build_bronze(con: duckdb.DuckDBPyConnection) -> None:
    """Nạp thô từ CSV vào schema bronze."""
    con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
    raw = config.RAW_DIR
    con.execute(
        f"CREATE OR REPLACE TABLE bronze.destinations AS "
        f"SELECT * FROM read_csv_auto('{raw / 'destinations.csv'}', header=true)"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE bronze.hotels AS "
        f"SELECT * FROM read_csv_auto('{raw / 'hotels.csv'}', header=true)"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE bronze.bookings AS "
        f"SELECT * FROM read_csv_auto('{raw / 'bookings.csv'}', header=true)"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE bronze.payments AS "
        f"SELECT * FROM read_csv_auto('{raw / 'payments.csv'}', header=true)"
    )
    logger.info("Bronze nạp xong.")


def build_silver(con: duckdb.DuckDBPyConnection) -> None:
    """Làm sạch + chuẩn hoá. Chỉ giữ booking hợp lệ (confirmed, amount>0, nights>0)."""
    con.execute("CREATE SCHEMA IF NOT EXISTS silver")
    con.execute(
        """
        CREATE OR REPLACE TABLE silver.bookings AS
        SELECT
            b.booking_id,
            b.hotel_id,
            b.destination_id,
            d.name        AS destination_name,
            d.region,
            b.channel,
            CAST(b.created_at AS TIMESTAMP) AS created_at,
            CAST(b.created_at AS DATE)      AS booking_date,
            b.nights,
            b.rooms,
            b.amount_vnd,
            b.status
        FROM bronze.bookings b
        JOIN bronze.destinations d USING (destination_id)
        WHERE b.status = 'confirmed'
          AND b.amount_vnd > 0
          AND b.nights > 0
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE silver.payments AS
        SELECT p.payment_id, p.booking_id, p.method, p.amount_vnd,
               CAST(p.paid_at AS TIMESTAMP) AS paid_at
        FROM bronze.payments p
        JOIN silver.bookings b USING (booking_id)
        """
    )
    logger.info("Silver làm sạch xong.")


def build_gold(con: duckdb.DuckDBPyConnection) -> None:
    """Marts tổng hợp."""
    con.execute("CREATE SCHEMA IF NOT EXISTS gold")

    # mart 1: KPI theo điểm đến
    con.execute(
        """
        CREATE OR REPLACE TABLE gold.mart_destination AS
        SELECT
            destination_id,
            destination_name,
            region,
            COUNT(*)                          AS bookings,
            SUM(rooms)                        AS rooms_sold,
            SUM(nights * rooms)               AS room_nights,
            SUM(amount_vnd)                   AS revenue_vnd,
            CAST(ROUND(AVG(amount_vnd)) AS BIGINT) AS avg_booking_vnd
        FROM silver.bookings
        GROUP BY 1, 2, 3
        ORDER BY revenue_vnd DESC
        """
    )

    # mart 2: doanh thu theo ngày
    con.execute(
        """
        CREATE OR REPLACE TABLE gold.mart_daily_revenue AS
        SELECT
            booking_date,
            COUNT(*)        AS bookings,
            SUM(amount_vnd) AS revenue_vnd
        FROM silver.bookings
        GROUP BY 1
        ORDER BY booking_date
        """
    )

    # mart 3: theo kênh
    con.execute(
        """
        CREATE OR REPLACE TABLE gold.mart_channel AS
        SELECT
            channel,
            COUNT(*)        AS bookings,
            SUM(amount_vnd) AS revenue_vnd
        FROM silver.bookings
        GROUP BY 1
        ORDER BY revenue_vnd DESC
        """
    )
    logger.info("Gold marts xong.")


def export_marts(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Xuất các bảng gold ra parquet trong data/marts/."""
    config.ensure_dirs()
    out = []
    for tbl in ("mart_destination", "mart_daily_revenue", "mart_channel"):
        path = config.MARTS_DIR / f"{tbl}.parquet"
        con.execute(f"COPY gold.{tbl} TO '{path}' (FORMAT PARQUET)")
        out.append(str(path))
    logger.info("Đã export {} marts -> parquet.", len(out))
    return out


def run_batch() -> dict[str, int]:
    """Chạy toàn bộ batch, trả về vài KPI tổng để gate/lineage dùng."""
    con = connect()
    try:
        build_bronze(con)
        build_silver(con)
        build_gold(con)
        export_marts(con)
        kpi = con.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount_vnd),0) AS rev FROM silver.bookings"
        ).fetchone()
        return {"valid_bookings": int(kpi[0]), "total_revenue_vnd": int(kpi[1])}
    finally:
        con.close()


if __name__ == "__main__":
    print(run_batch())
