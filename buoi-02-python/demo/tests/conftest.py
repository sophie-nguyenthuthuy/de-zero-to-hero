"""Fixtures dùng chung cho test ETL PhởViệt."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from phoviet_etl.config import Settings


@pytest.fixture
def settings() -> Settings:
    """Settings xác định (deterministic) cho test."""
    return Settings(chunk_size=2, log_level="WARNING", valid_vat_rates=[8, 10])


# Dataset nhỏ, cố định: 3 dòng tốt + 2 dòng lỗi.
_GOOD_ROWS: list[dict[str, object]] = [
    {
        "txn_id": "G1",
        "branch_code": "Q1",
        "item_name": "Phở bò",
        "qty": 2,
        "unit_price": 65000,
        "vat_rate": 10,
        "payment_method": "CASH",
        "sold_at": "2026-05-30 08:30:00",
    },
    {
        "txn_id": "G2",
        "branch_code": "CG",
        "item_name": "Trà đá",
        "qty": 1,
        "unit_price": 5000,
        "vat_rate": 8,
        "payment_method": "MOMO",
        "sold_at": "2026-05-30 12:15:00",
    },
    {
        "txn_id": "G3",
        "branch_code": "Q1",
        "item_name": "Cà phê sữa đá",
        "qty": 3,
        "unit_price": 25000,
        "vat_rate": 8,
        "payment_method": "ZALOPAY",
        "sold_at": "2026-05-30 19:45:00",
    },
]

_BAD_ROWS: list[dict[str, object]] = [
    {
        "txn_id": "B1",
        "branch_code": "ZZ",
        "item_name": "Phở bò",
        "qty": 1,
        "unit_price": 65000,
        "vat_rate": 10,
        "payment_method": "CASH",
        "sold_at": "2026-05-30 08:00:00",
    },
    {
        "txn_id": "B2",
        "branch_code": "Q1",
        "item_name": "Phở bò",
        "qty": 1,
        "unit_price": 65000,
        "vat_rate": 5,
        "payment_method": "CASH",
        "sold_at": "2026-05-30 08:00:00",
    },
]


@pytest.fixture
def good_rows() -> list[dict[str, object]]:
    return [dict(r) for r in _GOOD_ROWS]


@pytest.fixture
def bad_rows() -> list[dict[str, object]]:
    return [dict(r) for r in _BAD_ROWS]


@pytest.fixture
def input_dir(tmp_path: Path) -> Path:
    """Thư mục input với 1 CSV (good) + 1 JSONL (good + bad)."""
    d = tmp_path / "in"
    d.mkdir()

    fields = list(_GOOD_ROWS[0].keys())
    csv_path = d / "pos.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(_GOOD_ROWS[:2])

    jsonl_path = d / "pos.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for r in [_GOOD_ROWS[2], *_BAD_ROWS]:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    return d


@pytest.fixture
def out_dir(tmp_path: Path) -> Path:
    return tmp_path / "out"
