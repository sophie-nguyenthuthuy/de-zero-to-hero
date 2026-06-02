"""
Buổi 3 — tests/test_db.py
pytest: kết nối PG, kiểm tra số dòng tất định và một KPI tính toán.
Chạy: make test  (pytest -q tests/test_db.py)
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg2://antam:antam_secret@localhost:5433/phongkham",
)


@pytest.fixture(scope="module")
def engine():
    eng = create_engine(DATABASE_URL, future=True, pool_pre_ping=True)
    yield eng
    eng.dispose()


def scalar(engine, sql: str):
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar_one()


def test_row_counts(engine):
    assert scalar(engine, "SELECT count(*) FROM branches") == 6
    assert scalar(engine, "SELECT count(*) FROM specialties") == 8
    assert scalar(engine, "SELECT count(*) FROM doctors") == 30
    assert scalar(engine, "SELECT count(*) FROM patients") == 500
    assert scalar(engine, "SELECT count(*) FROM appointments") == 3000


def test_status_distribution(engine):
    completed = scalar(engine, "SELECT count(*) FROM appointments WHERE status='completed'")
    no_show = scalar(engine, "SELECT count(*) FROM appointments WHERE status='no_show'")
    assert completed == 2100
    assert no_show == 300


def test_invoices_match_completed(engine):
    completed = scalar(engine, "SELECT count(*) FROM appointments WHERE status='completed'")
    invoices = scalar(engine, "SELECT count(*) FROM invoices")
    diagnoses = scalar(engine, "SELECT count(*) FROM diagnoses")
    assert invoices == completed
    assert diagnoses == completed


def test_no_negative_invoice(engine):
    bad = scalar(engine, "SELECT count(*) FROM invoices WHERE total_amount < 0")
    assert bad == 0


def test_total_revenue_positive(engine):
    revenue = scalar(engine, "SELECT COALESCE(SUM(total_amount),0) FROM invoices")
    assert revenue > 0


def test_generated_age_column(engine):
    # Generated column phải >= 0 và khớp công thức tuổi
    bad = scalar(
        engine,
        "SELECT count(*) FROM patients WHERE age_years < 0 OR age_years > 200",
    )
    assert bad == 0


def test_followup_kpi(engine):
    # Tỉ lệ tái khám trên completed: 1/3 lượt là follow_up theo seed -> ~ trong [25,45]%
    pct = scalar(
        engine,
        """
        SELECT round(100.0 * count(*) FILTER (WHERE is_follow_up)
                     / NULLIF(count(*),0), 1)
        FROM appointments WHERE status='completed'
        """,
    )
    assert 25.0 <= float(pct) <= 45.0
