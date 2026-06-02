"""BRONZE — nạp dữ liệu RAW vào lakehouse (append, schema-on-read tối thiểu).

Bronze KHÔNG làm sạch: giữ nguyên record bẩn (giá âm, district sai chính tả...) để
tầng silver xử lý. Mỗi file listings_*.json = 1 batch append (mô phỏng ingest theo ngày,
tạo nhiều snapshot trên Iceberg).
"""

from __future__ import annotations

import json

import pandas as pd
from loguru import logger

from lakehouse.config import CONFIG
from lakehouse.engine import Engine, get_engine


def run(engine: Engine | None = None) -> None:
    engine = engine or get_engine()
    logger.info("BRONZE bắt đầu (engine={})", engine.name)

    # 1) listings: append theo từng file ngày -> nhiều snapshot
    files = sorted(CONFIG.data_dir.glob("listings_*.json"))
    if not files:
        raise FileNotFoundError(
            f"Không thấy listings_*.json trong {CONFIG.data_dir}. "
            "Chạy `make` generate trước (python -m lakehouse.generate_listings)."
        )
    for f in files:
        rows = json.loads(f.read_text(encoding="utf-8"))
        df = pd.DataFrame(rows)
        engine.write_bronze(df, "listings")

    # 2) agents (dimension)
    agents = pd.read_csv(CONFIG.data_dir / "agents.csv")
    engine.write_bronze(agents, "agents")

    # 3) price_history
    ph = pd.read_csv(CONFIG.data_dir / "price_history.csv")
    engine.write_bronze(ph, "price_history")

    total = len(engine.read_bronze("listings"))
    logger.success("BRONZE xong: bronze.listings có {} dòng (gồm cả record bẩn)", total)


if __name__ == "__main__":
    CONFIG.ensure_dirs()
    run()
