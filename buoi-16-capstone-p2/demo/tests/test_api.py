"""Test FastAPI serving qua httpx TestClient trên marts fixture."""

from __future__ import annotations

import importlib

import duckdb
from fastapi.testclient import TestClient


def _truth(config) -> tuple[int, int]:
    """Ground-truth bookings + revenue đọc thẳng từ silver (khớp marts)."""
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        row = con.execute("SELECT COUNT(*), SUM(amount_vnd) FROM silver.bookings").fetchone()
    finally:
        con.close()
    return int(row[0]), int(row[1])


def _client(built_warehouse):
    """Dựng marts + live KPI rồi reload api để trỏ đúng MARTS_DIR tạm."""
    config, _ = built_warehouse
    # tạo live KPI snapshot để /live/bookings có dữ liệu
    from dulichviet.streaming import run_stream

    importlib.reload(run_stream)
    run_stream.run(n_events=120, live=False)

    import dulichviet.serving.api as api

    importlib.reload(api)
    return TestClient(api.app), config


def test_health(built_warehouse):
    client, _ = _client(built_warehouse)
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["marts_ready"]["mart_destination"] is True
    assert body["live_ready"] is True


def test_kpi_overview_shape_and_values(built_warehouse):
    client, config = _client(built_warehouse)
    exp_n, exp_rev = _truth(config)
    r = client.get("/kpi/overview")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"batch", "live"}
    assert body["batch"]["destinations"] == 7
    # khớp marts batch (ground-truth từ silver)
    assert body["batch"]["bookings"] == exp_n
    assert body["batch"]["revenue_vnd"] == exp_rev
    assert body["live"]["total_bookings"] >= 1


def test_destinations_top(built_warehouse):
    client, _ = _client(built_warehouse)
    r = client.get("/destinations/top?limit=3")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3
    revs = [it["revenue_vnd"] for it in body["items"]]
    assert revs == sorted(revs, reverse=True)  # giảm dần
    for it in body["items"]:
        assert {
            "destination_id",
            "destination_name",
            "region",
            "bookings",
            "revenue_vnd",
            "avg_booking_vnd",
        } <= set(it)


def test_revenue_daily(built_warehouse):
    client, config = _client(built_warehouse)
    _, exp_rev = _truth(config)
    r = client.get("/revenue/daily")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 1
    total = sum(it["revenue_vnd"] for it in items)
    assert total == exp_rev  # tổng theo ngày == tổng silver


def test_live_bookings(built_warehouse):
    client, _ = _client(built_warehouse)
    r = client.get("/live/bookings")
    assert r.status_code == 200
    body = r.json()
    assert {
        "windows",
        "total_bookings",
        "avg_bookings_per_minute",
        "live_revenue_vnd",
        "top_destinations",
    } <= set(body)
    assert body["total_bookings"] >= 1
