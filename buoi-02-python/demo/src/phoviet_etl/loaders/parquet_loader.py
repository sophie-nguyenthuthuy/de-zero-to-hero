"""ParquetLoader — ghi CleanSale ra Parquet phân vùng theo chi nhánh & ngày.

Cấu trúc output::

    out/sales/branch_code=Q1/sale_date=2026-05-30/part.parquet
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from loguru import logger

from ..models import CleanSale
from ..result import LoadError


class ParquetLoader:
    """Ghi danh sách :class:`CleanSale` thành dataset Parquet phân vùng."""

    PARTITION_COLS = ["branch_code", "sale_date"]

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.dataset_dir = output_dir / "sales"

    def load(self, sales: list[CleanSale], *, dry_run: bool = False) -> int:
        """Ghi và trả về số dòng đã ghi. ``dry_run`` thì chỉ đếm, không ghi."""
        if not sales:
            logger.warning("Không có bản ghi sạch để ghi Parquet")
            return 0

        frame = pd.DataFrame([s.model_dump() for s in sales])
        # sold_at là datetime -> để pyarrow tự suy kiểu timestamp.
        frame["sold_at"] = pd.to_datetime(frame["sold_at"])

        if dry_run:
            logger.info("[dry-run] Bỏ qua ghi {} dòng Parquet", len(frame))
            return len(frame)

        try:
            self.dataset_dir.mkdir(parents=True, exist_ok=True)
            table = pa.Table.from_pandas(frame, preserve_index=False)
            pq.write_to_dataset(
                table,
                root_path=str(self.dataset_dir),
                partition_cols=self.PARTITION_COLS,
                existing_data_behavior="delete_matching",
            )
        except (OSError, pa.ArrowException) as exc:
            raise LoadError(f"Ghi Parquet thất bại: {exc}") from exc

        logger.success("Đã ghi {} dòng Parquet -> {}", len(frame), self.dataset_dir)
        return len(frame)

    def count_partitions(self) -> int:
        """Đếm số file part.parquet đã ghi (tiện cho test)."""
        if not self.dataset_dir.exists():
            return 0
        return len(list(self.dataset_dir.rglob("*.parquet")))
