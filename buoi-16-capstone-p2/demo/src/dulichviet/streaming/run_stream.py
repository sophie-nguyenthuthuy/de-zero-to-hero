"""Chạy producer -> processor: ghi live KPIs ra parquet/DuckDB + in real-time ra rich.

Đây là "snapshot streaming" cho demo day: phát N event mô phỏng, gom cửa sổ,
in bảng KPI live ra console và lưu snapshot để lớp serving đọc.
"""

from __future__ import annotations

import json
import time

import duckdb
import pandas as pd
from loguru import logger
from rich.console import Console
from rich.live import Live
from rich.table import Table

from dulichviet import config
from dulichviet.streaming import processor, producer
from dulichviet.streaming.events import BaseEvent

_DEST_NAME = {d["destination_id"]: d["name"] for d in config.DESTINATIONS}


def _render_table(snapshot: dict) -> Table:
    t = Table(title="KPI streaming — DuLịchViệt (live)", title_style="bold cyan")
    t.add_column("Chỉ số", style="bold")
    t.add_column("Giá trị", justify="right")
    t.add_row("Số cửa sổ", str(snapshot["windows"]))
    t.add_row("Tổng booking", str(snapshot["total_bookings"]))
    t.add_row("Tổng click", str(snapshot["total_clicks"]))
    t.add_row("Đặt phòng/phút (TB)", f"{snapshot['avg_bookings_per_minute']:.2f}")
    t.add_row("Doanh thu live (VND)", f"{snapshot['total_revenue_vnd']:,}")
    tops = ", ".join(
        f"{_DEST_NAME.get(d['destination_id'], d['destination_id'])}({d['hits']})"
        for d in snapshot["top_destinations"][:3]
    )
    t.add_row("Điểm đến hot", tops)
    return t


def persist_snapshot(snapshot: dict) -> dict[str, str]:
    """Ghi snapshot ra JSON + parquet (per-window) + bảng DuckDB live_kpi."""
    config.ensure_dirs()
    json_path = config.STREAM_DIR / "live_kpi.json"
    json_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")

    # per-window -> parquet để serving / phân tích
    rows = snapshot["per_window"]
    parquet_path = config.STREAM_DIR / "live_windows.parquet"
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS live")
        con.register(
            "tmp_windows",
            pd.DataFrame(
                [
                    {
                        "window_start": r["window_start"],
                        "window_seconds": r["window_seconds"],
                        "bookings": r["bookings"],
                        "clicks": r["clicks"],
                        "bookings_per_minute": r["bookings_per_minute"],
                        "live_revenue_vnd": r["live_revenue_vnd"],
                    }
                    for r in rows
                ]
            ),
        )
        con.execute("CREATE OR REPLACE TABLE live.windows AS SELECT * FROM tmp_windows")
        con.execute(f"COPY live.windows TO '{parquet_path}' (FORMAT PARQUET)")
    finally:
        con.close()
    return {"json": str(json_path), "parquet": str(parquet_path)}


def run(
    n_events: int = 300,
    window_seconds: int = config.WINDOW_SECONDS,
    live: bool = True,
    refresh_steps: int = 6,
) -> dict:
    """Phát event, gom cửa sổ, in live, lưu snapshot. Trả về snapshot tổng."""
    events: list[BaseEvent] = producer.simulate_events(n=n_events)
    console = Console()

    if live and console.is_terminal:
        # Vẽ tăng dần để có cảm giác real-time trên sân khấu demo.
        chunk = max(1, n_events // refresh_steps)
        with Live(console=console, refresh_per_second=8) as live_view:
            for upto in range(chunk, n_events + 1, chunk):
                snap = processor.overall_snapshot(events[:upto], window_seconds)
                live_view.update(_render_table(snap))
                time.sleep(0.15)
            snapshot = processor.overall_snapshot(events, window_seconds)
            live_view.update(_render_table(snapshot))
    else:
        snapshot = processor.overall_snapshot(events, window_seconds)
        console.print(_render_table(snapshot))

    paths = persist_snapshot(snapshot)
    logger.info("Live KPI snapshot đã lưu: {}", paths)
    return snapshot


if __name__ == "__main__":
    run()
