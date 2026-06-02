"""DuckDB warehouse helpers: nạp silver parquet thành VIEW, chạy mart SQL.

Đây là nơi GOLD được hiện thực hoá *trên DuckDB* (đúng tinh thần lakehouse:
parquet là storage, DuckDB là engine truy vấn). Các file SQL nằm ở sql/.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
from loguru import logger

from dulichviet.config import SETTINGS

SILVER_TABLES = ["bookings", "inventory", "customers", "reviews", "payments", "partner_feed"]

# Thứ tự chạy mart (gold table name -> sql file).
GOLD_MARTS = [
    ("gmv_by_destination_month", "gmv_by_destination_month.sql"),
    ("occupancy_by_item", "occupancy_by_item.sql"),
    ("aov", "aov.sql"),
    ("review_sentiment", "review_sentiment.sql"),
    ("top_tours", "top_tours.sql"),
    ("customer_cohort", "customer_cohort.sql"),
]


def connect(path: Path | None = None) -> duckdb.DuckDBPyConnection:
    path = path or SETTINGS.warehouse_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path))


def register_silver(con: duckdb.DuckDBPyConnection, silver_dir: Path | None = None) -> None:
    """Tạo VIEW silver_<table> trỏ tới parquet tương ứng."""
    silver_dir = silver_dir or SETTINGS.silver_dir
    for t in SILVER_TABLES:
        p = silver_dir / f"{t}.parquet"
        con.execute(
            f"CREATE OR REPLACE VIEW silver_{t} AS SELECT * FROM read_parquet('{p.as_posix()}')"
        )


def build_gold(
    con: duckdb.DuckDBPyConnection, sql_dir: Path | None = None, gold_dir: Path | None = None
) -> dict[str, pd.DataFrame]:
    """Chạy từng mart SQL -> tạo bảng gold_<name> + ghi parquet. Trả về map df."""
    sql_dir = sql_dir or SETTINGS.sql_dir
    gold_dir = gold_dir or SETTINGS.gold_dir
    gold_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, pd.DataFrame] = {}
    for name, fname in GOLD_MARTS:
        sql = (sql_dir / fname).read_text(encoding="utf-8")
        con.execute(f"CREATE OR REPLACE TABLE gold_{name} AS {sql}")
        df = con.execute(f"SELECT * FROM gold_{name}").fetchdf()
        df.to_parquet(gold_dir / f"{name}.parquet", index=False)
        results[name] = df
        logger.info("gold[{}]: {} dòng", name, len(df))
    return results


def run_pipeline_sql(silver_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Tiện ích: mở kết nối, đăng ký silver, build toàn bộ gold."""
    con = connect()
    try:
        register_silver(con, silver_dir)
        return build_gold(con)
    finally:
        con.close()
