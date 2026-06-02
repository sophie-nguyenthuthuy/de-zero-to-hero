"""Orchestration: ráp extractors -> transformer -> loaders.

Sinh metrics (rows in/out/rejected), log bằng loguru, hỗ trợ lọc theo
chi nhánh / ngày và chế độ dry-run.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from loguru import logger
from rich.console import Console
from tqdm import tqdm

from .config import Settings
from .extractors import discover_extractors
from .loaders import ParquetLoader, ReportLoader, build_summary
from .models import CleanSale
from .result import ETLError, RejectedRow
from .transformers import SaleTransformer, TransformResult


@dataclass
class PipelineMetrics:
    """Số liệu tổng quan sau khi chạy pipeline."""

    rows_in: int = 0
    rows_out: int = 0
    rows_rejected: int = 0
    parquet_rows: int = 0
    rejected: list[RejectedRow] | None = None


class Pipeline:
    """Điều phối toàn bộ ETL POS PhởViệt."""

    def __init__(self, settings: Settings, console: Console | None = None) -> None:
        self.settings = settings
        self.console = console or Console()
        self.transformer = SaleTransformer(settings)

    def run(
        self,
        *,
        input_dir: Path,
        output_dir: Path,
        branch: str | None = None,
        date: str | None = None,
        write_report: bool = True,
        dry_run: bool = False,
    ) -> PipelineMetrics:
        """Chạy ETL và trả về :class:`PipelineMetrics`."""
        if not input_dir.exists():
            raise ETLError(f"Thư mục input không tồn tại: {input_dir}")

        logger.info("Bắt đầu ETL | input={} output={}", input_dir, output_dir)
        extractors = discover_extractors(input_dir, self.settings.chunk_size)
        if not extractors:
            raise ETLError(f"Không tìm thấy file CSV/JSONL trong {input_dir}")

        result = TransformResult()
        rows_in = 0

        # --- EXTRACT + TRANSFORM theo chunk ---
        for ext in tqdm(extractors, desc="Đọc file POS", unit="file"):
            for chunk in ext.extract():
                rows_in += len(chunk)
                self.transformer.transform_chunk(chunk, result)

        # --- Lọc theo branch/date nếu có ---
        clean = self._filter(result.clean, branch=branch, date=date)

        metrics = PipelineMetrics(
            rows_in=rows_in,
            rows_out=len(clean),
            rows_rejected=len(result.rejected),
            rejected=result.rejected,
        )

        # --- LOAD ---
        parquet = ParquetLoader(output_dir)
        metrics.parquet_rows = parquet.load(clean, dry_run=dry_run)

        if write_report:
            summary = build_summary(clean, rows_in=rows_in, rows_rejected=len(result.rejected))
            report = ReportLoader(output_dir, console=self.console)
            report.write_json(summary, dry_run=dry_run)
            report.render_console(summary)

        logger.success(
            "Xong ETL | in={} out={} rejected={}",
            metrics.rows_in,
            metrics.rows_out,
            metrics.rows_rejected,
        )
        return metrics

    @staticmethod
    def _filter(sales: list[CleanSale], *, branch: str | None, date: str | None) -> list[CleanSale]:
        result = sales
        if branch:
            bc = branch.upper()
            result = [s for s in result if s.branch_code == bc]
        if date:
            result = [s for s in result if s.sale_date == date]
        return result
