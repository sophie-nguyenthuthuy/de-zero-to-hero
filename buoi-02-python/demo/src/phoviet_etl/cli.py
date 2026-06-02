"""CLI typer cho ETL PhởViệt.

Ví dụ::

    python -m phoviet_etl.cli --input sample --report
    python -m phoviet_etl.cli --input sample --branch Q1 --date 2026-05-30
"""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from loguru import logger
from rich.console import Console

from .config import get_settings
from .pipeline import Pipeline
from .result import ETLError

app = typer.Typer(
    add_completion=False,
    help="ETL POS PhởViệt: nạp CSV/JSONL -> Parquet phân vùng + report ngày.",
)
console = Console()


def _setup_logging(level: str) -> None:
    logger.remove()
    logger.add(sys.stderr, level=level, format="<level>{level: <8}</level> | {message}")


@app.command()
def run(
    input: Path = typer.Option(
        Path("sample"), "--input", "-i", help="Thư mục chứa file POS (CSV/JSONL)."
    ),
    out: Path = typer.Option(Path("out"), "--out", "-o", help="Thư mục output (Parquet + report)."),
    branch: str | None = typer.Option(
        None, "--branch", "-b", help="Lọc theo mã chi nhánh, ví dụ Q1."
    ),
    date: str | None = typer.Option(None, "--date", "-d", help="Lọc theo ngày YYYY-MM-DD."),
    report: bool = typer.Option(False, "--report", "-r", help="Sinh report JSON + bảng rich."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Chạy thử, không ghi ra đĩa."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Bật log chi tiết (DEBUG)."),
) -> None:
    """Chạy pipeline ETL POS PhởViệt."""
    settings = get_settings()
    _setup_logging("DEBUG" if verbose else settings.log_level)

    pipeline = Pipeline(settings, console=console)
    try:
        metrics = pipeline.run(
            input_dir=input,
            output_dir=out,
            branch=branch,
            date=date,
            write_report=report,
            dry_run=dry_run,
        )
    except ETLError as exc:
        logger.error("ETL thất bại: {}", exc)
        raise typer.Exit(code=1) from exc

    if metrics.rows_out == 0:
        logger.warning("Không có bản ghi sạch nào sau khi lọc.")
        raise typer.Exit(code=2)


def main() -> None:  # pragma: no cover - entrypoint mỏng
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
