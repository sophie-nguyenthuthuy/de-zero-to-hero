"""FastAPI serving layer — đọc marts parquet (gold) + live KPI snapshot.

Endpoints:
  GET /health                -> trạng thái + dữ liệu sẵn sàng chưa
  GET /kpi/overview          -> KPI tổng (batch + live)
  GET /destinations/top      -> top điểm đến theo doanh thu (batch) ?limit=
  GET /revenue/daily         -> doanh thu theo ngày (batch)
  GET /live/bookings         -> KPI streaming (đặt phòng/phút, doanh thu live, điểm đến hot)
  GET /                      -> dashboard HTML tĩnh

Đọc dữ liệu qua DuckDB (query parquet trực tiếp), tách rời pipeline batch.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from dulichviet import __version__, config

app = FastAPI(title="DuLịchViệt — Serving API", version=__version__)

_DEST_NAME = {d["destination_id"]: d["name"] for d in config.DESTINATIONS}


def _q(sql: str) -> list[dict]:
    """Chạy query DuckDB in-memory trên parquet, trả về list dict."""
    con = duckdb.connect(":memory:")
    try:
        rel = con.execute(sql)
        cols = [c[0] for c in rel.description]
        return [dict(zip(cols, row, strict=True)) for row in rel.fetchall()]
    finally:
        con.close()


def _mart(name: str) -> Path:
    return config.MARTS_DIR / f"{name}.parquet"


def _require(path: Path) -> None:
    if not path.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Mart chưa sẵn sàng: {path.name}. Hãy chạy `make batch` trước.",
        )


@app.get("/health")
def health() -> dict:
    marts = ["mart_destination", "mart_daily_revenue", "mart_channel"]
    ready = {m: _mart(m).exists() for m in marts}
    live = (config.STREAM_DIR / "live_kpi.json").exists()
    return {"status": "ok", "marts_ready": ready, "live_ready": live}


@app.get("/kpi/overview")
def kpi_overview() -> dict:
    p = _mart("mart_destination")
    _require(p)
    agg = _q(
        f"SELECT COUNT(*) AS destinations, SUM(bookings) AS bookings, "
        f"SUM(revenue_vnd) AS revenue_vnd, SUM(room_nights) AS room_nights "
        f"FROM read_parquet('{p}')"
    )[0]
    live = _live_kpi_or_none()
    return {
        "batch": {
            "destinations": int(agg["destinations"] or 0),
            "bookings": int(agg["bookings"] or 0),
            "revenue_vnd": int(agg["revenue_vnd"] or 0),
            "room_nights": int(agg["room_nights"] or 0),
        },
        "live": live,
    }


@app.get("/destinations/top")
def destinations_top(limit: int = Query(5, ge=1, le=50)) -> dict:
    p = _mart("mart_destination")
    _require(p)
    rows = _q(
        f"SELECT destination_id, destination_name, region, bookings, revenue_vnd, "
        f"avg_booking_vnd FROM read_parquet('{p}') ORDER BY revenue_vnd DESC LIMIT {int(limit)}"
    )
    for r in rows:
        r["bookings"] = int(r["bookings"])
        r["revenue_vnd"] = int(r["revenue_vnd"])
        r["avg_booking_vnd"] = int(r["avg_booking_vnd"])
    return {"items": rows, "count": len(rows)}


@app.get("/revenue/daily")
def revenue_daily() -> dict:
    p = _mart("mart_daily_revenue")
    _require(p)
    rows = _q(
        f"SELECT CAST(booking_date AS VARCHAR) AS date, bookings, revenue_vnd "
        f"FROM read_parquet('{p}') ORDER BY booking_date"
    )
    for r in rows:
        r["bookings"] = int(r["bookings"])
        r["revenue_vnd"] = int(r["revenue_vnd"])
    return {"items": rows, "count": len(rows)}


def _live_kpi_or_none() -> dict | None:
    path = config.STREAM_DIR / "live_kpi.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    tops = [
        {
            "destination_id": d["destination_id"],
            "name": _DEST_NAME.get(d["destination_id"], d["destination_id"]),
            "hits": d["hits"],
        }
        for d in data.get("top_destinations", [])
    ]
    return {
        "windows": data.get("windows"),
        "total_bookings": data.get("total_bookings"),
        "total_clicks": data.get("total_clicks"),
        "avg_bookings_per_minute": data.get("avg_bookings_per_minute"),
        "live_revenue_vnd": data.get("total_revenue_vnd"),
        "top_destinations": tops,
    }


@app.get("/live/bookings")
def live_bookings() -> dict:
    live = _live_kpi_or_none()
    if live is None:
        raise HTTPException(
            status_code=503, detail="Live KPI chưa có. Hãy chạy `make stream` trước."
        )
    return live


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    html = Path(__file__).with_name("dashboard.html")
    return html.read_text(encoding="utf-8")
