"""GOLD — các bảng tổng hợp phục vụ BI/báo cáo (đọc từ silver + price_history).

Sinh 4 bảng gold:
  gold.price_per_m2_by_district  — giá TB/m2 theo (tỉnh, quận)
  gold.count_by_property_type    — số tin theo loại BĐS
  gold.sold_ratio_by_province    — tỉ lệ đã bán theo tỉnh
  gold.price_volatility          — biến động giá theo listing_id (từ price_history)
"""

from __future__ import annotations

import pandas as pd
from loguru import logger

from lakehouse import transforms
from lakehouse.config import CONFIG
from lakehouse.engine import Engine, get_engine


def run(engine: Engine | None = None) -> dict[str, pd.DataFrame]:
    engine = engine or get_engine()
    logger.info("GOLD bắt đầu (engine={})", engine.name)

    silver = engine.read_silver("listings")
    if silver.empty:
        raise RuntimeError("silver.listings rỗng — chạy silver trước.")
    price_history = engine.read_bronze("price_history")

    results = {
        "price_per_m2_by_district": transforms.gold_price_per_m2_by_district(silver),
        "count_by_property_type": transforms.gold_count_by_property_type(silver),
        "sold_ratio_by_province": transforms.gold_sold_ratio_by_province(silver),
        "price_volatility": transforms.gold_price_volatility(price_history),
    }

    for name, df in results.items():
        engine.write_gold(df, name)

    logger.success("GOLD xong: {} bảng", len(results))
    return results


def _print_preview(results: dict[str, pd.DataFrame]) -> None:
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 140)
    for name, df in results.items():
        print(f"\n===== gold.{name} (top 8) =====")
        print(df.head(8).to_string(index=False))


if __name__ == "__main__":
    CONFIG.ensure_dirs()
    res = run()
    _print_preview(res)
