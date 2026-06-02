"""Dựng star schema + marts trong DuckDB - BẢN CHẠY ĐƯỢC, KHÔNG CẦN DOCKER.

Quy trình:
  1. Nếu chưa có dữ liệu sinh sẵn -> gọi generate_data.generate().
  2. Mở DuckDB file, register 5 bảng raw (từ CSV/Parquet).
  3. Chạy sql/duckdb/build_star.sql để dựng dim_*, fact_sales, mart_*.

Đây là target của test (KPI assert chính xác) và là backend cho query_api.

Chạy:  python -m serving.build_duckdb
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from . import config, generate_data


def _split_sql(sql_text: str) -> list[str]:
    """Tách script SQL thành từng câu lệnh theo ';' (bỏ comment dòng & rỗng)."""
    statements: list[str] = []
    buf: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or not stripped:
            continue
        buf.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(buf).rstrip().rstrip(";"))
            buf = []
    if buf:
        tail = "\n".join(buf).strip().rstrip(";")
        if tail:
            statements.append(tail)
    return [s for s in statements if s.strip()]


def _register_raw(con: duckdb.DuckDBPyConnection) -> None:
    """Register 5 view raw từ file dữ liệu sinh ra."""
    sales = pd.read_parquet(config.SALES_PARQUET)
    store = pd.read_csv(config.STORES_CSV)
    product = pd.read_csv(config.PRODUCTS_CSV)
    customer = pd.read_csv(config.CUSTOMERS_CSV)
    employee = pd.read_csv(config.EMPLOYEES_CSV)

    con.register("raw_sales", sales)
    con.register("raw_store", store)
    con.register("raw_product", product)
    con.register("raw_customer", customer)
    con.register("raw_employee", employee)


def build(
    duckdb_path: Path | None = None,
    regenerate: bool = False,
) -> Path:
    """Dựng toàn bộ serving DB. Trả về đường dẫn file DuckDB."""
    duckdb_path = Path(duckdb_path or config.DUCKDB_PATH)
    config.ensure_dirs()

    if regenerate or not config.SALES_PARQUET.exists():
        generate_data.generate()

    if duckdb_path.exists():
        duckdb_path.unlink()

    sql_text = config.DUCKDB_BUILD_SQL.read_text(encoding="utf-8")
    statements = _split_sql(sql_text)

    con = duckdb.connect(str(duckdb_path))
    try:
        _register_raw(con)
        for stmt in statements:
            con.execute(stmt)
        # Vật chất hoá các bảng (raw_* là view tạm trên DataFrame -> drop sau khi build)
        con.execute("DROP VIEW IF EXISTS raw_sales")
        con.execute("DROP VIEW IF EXISTS raw_store")
        con.execute("DROP VIEW IF EXISTS raw_product")
        con.execute("DROP VIEW IF EXISTS raw_customer")
        con.execute("DROP VIEW IF EXISTS raw_employee")
    finally:
        con.close()

    return duckdb_path


def connect(duckdb_path: Path | None = None) -> duckdb.DuckDBPyConnection:
    """Mở kết nối read-only tới serving DB (cho API/test)."""
    duckdb_path = Path(duckdb_path or config.DUCKDB_PATH)
    return duckdb.connect(str(duckdb_path), read_only=True)


def main() -> None:
    path = build(regenerate=True)
    con = duckdb.connect(str(path), read_only=True)
    try:
        n_fact = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
        rev = con.execute("SELECT SUM(line_amount) FROM fact_sales").fetchone()[0]
        n_rfm = con.execute("SELECT COUNT(*) FROM mart_customer_rfm").fetchone()[0]
        print(f"[build_duckdb] OK -> {path}")
        print(f"  fact_sales rows : {n_fact:,}")
        print(f"  tổng doanh thu  : {rev:,.0f} VND")
        print(f"  KH trong RFM    : {n_rfm}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
