"""
Buổi 3 — query_db.py
Kết nối PostgreSQL bằng SQLAlchemy 2.x, đọc dữ liệu vào pandas, in vài KPI.

Minh hoạ:
  - Engine có connection pooling
  - pandas.read_sql với câu lệnh tham số hoá (text + bindparams)
  - Một giao dịch ghi bằng engine.begin() (tự commit/rollback)
  - In bảng đẹp bằng rich
Chạy: make py   (hoặc python src/query_db.py)
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from sqlalchemy import create_engine, text

console = Console()

# Nạp .env nếu có (Makefile cũng export sẵn DATABASE_URL)
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg2://antam:antam_secret@localhost:5433/phongkham",
)


def get_engine():
    """Engine với pool cấu hình rõ ràng (pooling minh hoạ cho học viên)."""
    return create_engine(
        DATABASE_URL,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        future=True,
    )


def print_df(title: str, df: pd.DataFrame) -> None:
    table = Table(title=title, title_style="bold cyan")
    for col in df.columns:
        table.add_column(str(col))
    for _, row in df.iterrows():
        table.add_row(*[f"{v}" for v in row.tolist()])
    console.print(table)


def main() -> None:
    engine = get_engine()
    console.print(f"[green]Kết nối:[/green] {engine.url.render_as_string(hide_password=True)}")

    # 1) read_sql cơ bản: doanh thu theo chi nhánh
    rev_by_branch = pd.read_sql(
        text(
            """
            SELECT b.code AS chi_nhanh,
                   SUM(i.total_amount) AS doanh_thu,
                   COUNT(*)            AS so_hoa_don
            FROM invoices i
            JOIN appointments a ON a.appointment_id = i.appointment_id
            JOIN branches b     ON b.branch_id = a.branch_id
            GROUP BY b.code
            ORDER BY doanh_thu DESC
            """
        ),
        engine,
    )
    print_df("Doanh thu theo chi nhánh (VND)", rev_by_branch)

    # 2) Truy vấn THAM SỐ HOÁ: top bác sĩ của một chuyên khoa
    specialty = "Nội tổng quát"
    top_docs = pd.read_sql(
        text(
            """
            SELECT d.full_name AS bac_si,
                   SUM(i.total_amount) AS doanh_thu
            FROM invoices i
            JOIN appointments a ON a.appointment_id = i.appointment_id
            JOIN doctors d      ON d.doctor_id = a.doctor_id
            JOIN specialties s  ON s.specialty_id = d.specialty_id
            WHERE s.name = :spec
            GROUP BY d.full_name
            ORDER BY doanh_thu DESC
            LIMIT 5
            """
        ).bindparams(spec=specialty),
        engine,
    )
    print_df(f"Top bác sĩ — {specialty}", top_docs)

    # 3) Giao dịch ghi bằng engine.begin(): tạo bảng log nhỏ rồi ghi 1 dòng.
    #    engine.begin() tự COMMIT nếu OK, ROLLBACK nếu lỗi.
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS etl_run_log (
                    id          BIGSERIAL PRIMARY KEY,
                    note        TEXT NOT NULL,
                    rows_seen   INTEGER NOT NULL,
                    run_at      TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
        )
        total_invoices = conn.execute(text("SELECT count(*) FROM invoices")).scalar_one()
        conn.execute(
            text("INSERT INTO etl_run_log (note, rows_seen) VALUES (:n, :r)").bindparams(
                n="query_db.py demo run", r=int(total_invoices)
            )
        )
    console.print(f"[green]Đã ghi log ETL[/green] (rows_seen={total_invoices}) qua engine.begin().")

    # 4) Một vài KPI tổng hợp in nhanh
    kpis = pd.read_sql(
        text(
            """
            SELECT
              (SELECT count(*) FROM patients)                              AS so_benh_nhan,
              (SELECT count(*) FROM appointments)                          AS so_lich_kham,
              (SELECT count(*) FROM appointments WHERE status='completed') AS so_completed,
              (SELECT COALESCE(SUM(total_amount),0) FROM invoices)         AS tong_doanh_thu
            """
        ),
        engine,
    )
    print_df("KPI tổng quan", kpis)

    engine.dispose()


if __name__ == "__main__":
    main()
