"""CLI typer cho DuLịchViệt capstone.

Lệnh:
  dulichviet gen       — sinh nguồn
  dulichviet batch     — chạy bronze/silver/gold + export marts
  dulichviet stream    — chạy stream snapshot, in live KPI
  dulichviet run-all   — chạy DAG orchestrator (gen->batch->dq->stream->serving)
  dulichviet serve     — bật FastAPI (uvicorn)
  dulichviet demo      — run-all rồi in hướng dẫn mở dashboard
"""

from __future__ import annotations

import json

import typer
from rich import print as rprint

from dulichviet import config

app = typer.Typer(add_completion=False, help="DuLịchViệt — Capstone Part 2 (Buổi 16).")


@app.command()
def gen(n_bookings: int = 600) -> None:
    """Sinh dữ liệu nguồn."""
    from dulichviet.batch import generate_sources

    counts = generate_sources.generate(n_bookings=n_bookings)
    rprint({"counts": counts})


@app.command()
def batch() -> None:
    """Chạy pipeline batch + export marts."""
    from dulichviet.batch import pipeline

    rprint(pipeline.run_batch())


@app.command()
def stream(n_events: int = 300) -> None:
    """Chạy stream snapshot và in live KPI."""
    from dulichviet.streaming import run_stream

    snap = run_stream.run(n_events=n_events)
    rprint({"windows": snap["windows"], "live_revenue_vnd": snap["total_revenue_vnd"]})


@app.command(name="run-all")
def run_all(n_bookings: int = 600, n_events: int = 300) -> None:
    """Chạy DAG orchestrator đầu-cuối."""
    from dulichviet.orchestration import runner

    report = runner.run_all(n_bookings=n_bookings, n_events=n_events)
    rprint(report.to_dict())
    if report.halted:
        raise typer.Exit(code=1)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Bật FastAPI serving (uvicorn)."""
    import uvicorn

    uvicorn.run("dulichviet.serving.api:app", host=host, port=port, reload=False)


@app.command()
def demo(n_bookings: int = 600, n_events: int = 300) -> None:
    """Chạy toàn bộ rồi in hướng dẫn mở dashboard."""
    from dulichviet.orchestration import runner

    report = runner.run_all(n_bookings=n_bookings, n_events=n_events)
    rprint("[bold green]== Capstone đã chạy ==[/bold green]")
    rprint(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    rprint(f"[bold]Marts:[/bold] {config.MARTS_DIR}")
    rprint(f"[bold]Lineage:[/bold] {config.LINEAGE_PATH}")
    rprint(
        "\n[bold cyan]Mở dashboard:[/bold cyan] chạy `make serve` rồi vào http://127.0.0.1:8000/"
    )


if __name__ == "__main__":
    app()
