"""Query API phục vụ các mart đã pre-aggregate (đọc DuckDB).

Endpoints:
  GET /health                 - liveness
  GET /metrics                - liệt kê semantic metrics (semantic layer)
  GET /kpi/daily              - KPI doanh thu/AOV theo ngày (mart_daily_sales)
  GET /top-products?limit=N   - top sản phẩm theo doanh thu (mart_top_products)
  GET /rfm                     - phân khúc RFM khách hàng (mart_customer_rfm)
  GET /basket                  - basket size theo cửa hàng (mart_basket_size)

Đặc điểm "serving layer": API chỉ ĐỌC mart đã tính sẵn -> trả lời nhanh,
không tính toán nặng lúc request. Metric công thức lấy từ semantic.py.

Chạy:  uvicorn serving.query_api:app --reload   (hoặc make api)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
from fastapi import FastAPI, Query

from . import build_duckdb, config, semantic

app = FastAPI(
    title="SiêuThịMini Serving API",
    description="Buổi 11 - Consumption layer: phục vụ mart từ DuckDB.",
    version="1.0.0",
)


def _con() -> duckdb.DuckDBPyConnection:
    """Mở DuckDB; nếu chưa build thì build lần đầu."""
    if not Path(config.DUCKDB_PATH).exists():
        build_duckdb.build()
    return build_duckdb.connect()


def _rows(con: duckdb.DuckDBPyConnection, sql: str, params: list[Any] | None = None):
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> dict[str, Any]:
    """Semantic layer: định nghĩa metric dùng chung cho API + dashboard + test."""
    return {"metrics": semantic.list_metrics()}


@app.get("/kpi/daily")
def kpi_daily(
    store_key: int | None = Query(default=None, description="Lọc theo cửa hàng"),
) -> dict[str, Any]:
    con = _con()
    try:
        sql = (
            "SELECT order_date, "
            "SUM(revenue) AS revenue, "
            "SUM(orders)  AS orders, "
            "SUM(units)   AS units, "
            "SUM(revenue) * 1.0 / SUM(orders) AS aov "
            "FROM mart_daily_sales "
        )
        params: list[Any] = []
        if store_key is not None:
            sql += "WHERE store_key = ? "
            params.append(store_key)
        sql += "GROUP BY order_date ORDER BY order_date"
        data = _rows(con, sql, params)
        return {"count": len(data), "rows": data}
    finally:
        con.close()


@app.get("/top-products")
def top_products(limit: int = Query(default=10, ge=1, le=100)) -> dict[str, Any]:
    con = _con()
    try:
        sql = (
            "SELECT product_name, category, units, revenue, revenue_rank "
            "FROM mart_top_products ORDER BY revenue_rank LIMIT ?"
        )
        return {"rows": _rows(con, sql, [limit])}
    finally:
        con.close()


@app.get("/rfm")
def rfm(segment: str | None = Query(default=None)) -> dict[str, Any]:
    con = _con()
    try:
        sql = (
            "SELECT customer_name, loyalty_tier, recency_days, frequency, "
            "monetary, rfm_score, segment FROM mart_customer_rfm "
        )
        params: list[Any] = []
        if segment:
            sql += "WHERE segment = ? "
            params.append(segment)
        sql += "ORDER BY monetary DESC"
        return {"rows": _rows(con, sql, params)}
    finally:
        con.close()


@app.get("/basket")
def basket() -> dict[str, Any]:
    con = _con()
    try:
        sql = (
            "SELECT store_name, orders, line_items, avg_basket_size "
            "FROM mart_basket_size ORDER BY avg_basket_size DESC"
        )
        return {"rows": _rows(con, sql)}
    finally:
        con.close()


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
