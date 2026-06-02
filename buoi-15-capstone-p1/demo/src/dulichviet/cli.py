"""CLI cho DuLịchViệt capstone P1 (Typer + Rich).

Lệnh:
  dulichviet run     : chạy toàn bộ pipeline (gen->bronze->silver->DQ->gold).
  dulichviet step    : chạy một bước đơn lẻ (gỡ lỗi).
  dulichviet status  : in run report gần nhất + vài KPI gold.
"""

from __future__ import annotations

import json
import sys

import typer
from loguru import logger
from rich.console import Console
from rich.table import Table

from dulichviet.config import SETTINGS
from dulichviet.orchestration.dag import Context
from dulichviet.orchestration.pipeline import build_pipeline
from dulichviet.orchestration.runner import Runner

app = typer.Typer(add_completion=False, help="DuLịchViệt — Capstone P1 pipeline")
console = Console()


def _configure_logging(verbose: bool) -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level="DEBUG" if verbose else "INFO",
        format="<green>{time:HH:mm:ss}</green> | <level>{level:<8}</level> | {message}",
    )


@app.command()
def run(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Chạy toàn bộ pipeline và in run report."""
    _configure_logging(verbose)
    SETTINGS.ensure_dirs()
    dag = build_pipeline()
    report = Runner(dag).run(Context())

    table = Table(title="Run report — DuLịchViệt Capstone P1")
    table.add_column("Bước", style="cyan")
    table.add_column("Trạng thái")
    table.add_column("Lần thử", justify="right")
    table.add_column("Thời gian (s)", justify="right")
    for s in report.steps:
        color = {
            "success": "green",
            "failed": "red",
            "gate_failed": "red",
            "skipped": "yellow",
        }.get(s.status, "white")
        table.add_row(s.name, f"[{color}]{s.status}[/{color}]", str(s.attempts), f"{s.duration_s}")
    console.print(table)
    console.print(
        f"Tổng thời gian: [bold]{report.duration_s}s[/bold] | "
        f"Thành công: [bold]{report.success}[/bold]"
    )
    if not report.success:
        raise typer.Exit(code=1)


@app.command()
def step(name: str, verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Chạy một bước đơn lẻ theo tên (gen_sources|bronze|silver|dq_gate|gold)."""
    _configure_logging(verbose)
    SETTINGS.ensure_dirs()
    dag = build_pipeline()
    if name not in dag.tasks:
        console.print(f"[red]Không có bước:[/red] {name}. Có: {', '.join(dag.tasks)}")
        raise typer.Exit(code=2)
    task = dag.tasks[name]
    ctx = Context()
    out = task.run(ctx)
    console.print(f"[green]Đã chạy bước[/green] {name} -> {type(out).__name__}")


@app.command()
def status() -> None:
    """In run report gần nhất và một vài KPI gold tiêu biểu."""
    rp = SETTINGS.reports_dir / "run_report.json"
    if rp.exists():
        data = json.loads(rp.read_text(encoding="utf-8"))
        console.print(
            f"[bold]Pipeline:[/bold] {data['pipeline']} | "
            f"success={data['success']} | {data['duration_s']}s"
        )
        for s in data["steps"]:
            console.print(f"  - {s['name']:14s} {s['status']}")
    else:
        console.print("[yellow]Chưa có run report. Hãy chạy `dulichviet run`.[/yellow]")

    gold_dir = SETTINGS.gold_dir
    aov_path = gold_dir / "aov.parquet"
    if aov_path.exists():
        import pandas as pd

        aov = pd.read_parquet(aov_path)
        console.print("\n[bold]AOV:[/bold]")
        console.print(aov.to_string(index=False))


if __name__ == "__main__":  # pragma: no cover
    app()
