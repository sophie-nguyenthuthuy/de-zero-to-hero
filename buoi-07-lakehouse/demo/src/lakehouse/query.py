"""Truy vấn nhanh các bảng gold trên warehouse LOCAL (DuckDB) — phục vụ `make query`.

Khi chạy bằng compose, bạn sẽ truy vấn qua Trino (xem README, mục "Chạy thử").
Script này chỉ in vài bảng gold để kiểm tra nhanh không cần Docker.
"""

from __future__ import annotations

import pandas as pd

from lakehouse.config import CONFIG


def _read_gold(table: str) -> pd.DataFrame:
    f = CONFIG.local_warehouse / "gold" / table / "data.parquet"
    if not f.exists():
        raise FileNotFoundError(f"Chưa có {f}. Chạy `make local` (hoặc gold) trước.")
    return pd.read_parquet(f)


def main() -> None:
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 140)
    for table in (
        "price_per_m2_by_district",
        "count_by_property_type",
        "sold_ratio_by_province",
        "price_volatility",
    ):
        print(f"\n===== gold.{table} (top 10) =====")
        print(_read_gold(table).head(10).to_string(index=False))


if __name__ == "__main__":
    main()
