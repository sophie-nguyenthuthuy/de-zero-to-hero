"""Lớp BRONZE: land dữ liệu thô -> parquet, giữ nguyên (as-is) + metadata.

Bronze KHÔNG làm sạch. Nó chỉ:
  1. Đọc đa định dạng (qua extractors).
  2. Thêm cột metadata kỹ thuật (_source, _ingested_at, _run_date, _row_num).
  3. Ghi xuống parquet để các lớp sau đọc nhanh, ổn định schema.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from loguru import logger

from dulichviet.config import SETTINGS
from dulichviet.sources.extractors import extract_all


def _stamp(df: pd.DataFrame, source: str, run_date: str) -> pd.DataFrame:
    df = df.copy()
    df["_source"] = source
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat()
    df["_run_date"] = run_date
    df["_row_num"] = range(1, len(df) + 1)
    return df


def build_bronze(raw_dir: Path | None = None, bronze_dir: Path | None = None) -> dict[str, Path]:
    """Đọc tất cả nguồn -> ghi <source>.parquet vào bronze_dir. Trả về map path."""
    s = SETTINGS
    raw_dir = raw_dir or s.raw_dir
    bronze_dir = bronze_dir or s.bronze_dir
    bronze_dir.mkdir(parents=True, exist_ok=True)

    frames = extract_all(raw_dir)
    out: dict[str, Path] = {}
    for name, df in frames.items():
        stamped = _stamp(df, name, s.run_date)
        # ép mọi cột về string ở bronze để parquet ổn định, tránh lỗi kiểu hỗn hợp.
        for col in stamped.columns:
            if col != "_row_num":
                stamped[col] = stamped[col].astype("string")
        path = bronze_dir / f"{name}.parquet"
        stamped.to_parquet(path, index=False)
        out[name] = path
        logger.info("bronze[{}]: {} dòng -> {}", name, len(stamped), path.name)
    return out


def read_bronze(name: str, bronze_dir: Path | None = None) -> pd.DataFrame:
    bronze_dir = bronze_dir or SETTINGS.bronze_dir
    return pd.read_parquet(bronze_dir / f"{name}.parquet")


if __name__ == "__main__":  # pragma: no cover
    build_bronze()
