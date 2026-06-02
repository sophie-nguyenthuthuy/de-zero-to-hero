"""Sinh dữ liệu POS mẫu nhiều chi nhánh, nhiều ngày (CSV + JSONL).

Chèn sẵn vài bản ghi LỖI cố ý (món lạ, VAT sai, thời gian hỏng, trùng id,
chi nhánh không tồn tại, payment lạ) để minh hoạ cơ chế quarantine.

Cách dùng::

    python scripts/generate_sample.py --out data --days 3 --rows 400
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

BRANCHES = ["Q1", "CG", "TB", "HK"]
PAYMENTS = ["CASH", "MOMO", "ZALOPAY", "CARD"]
MENU: list[tuple[str, int]] = [
    ("Phở bò", 65000),
    ("Phở gà", 60000),
    ("Bún chả", 55000),
    ("Cơm tấm", 50000),
    ("Bún bò Huế", 60000),
    ("Trà đá", 5000),
    ("Cà phê sữa đá", 25000),
    ("Nước mía", 15000),
    ("Chả giò", 30000),
    ("Nem rán", 35000),
]


def _build_records(days: int, rows_per_day: int, seed: int) -> list[dict[str, object]]:
    rng = random.Random(seed)
    base = datetime(2026, 5, 30, 0, 0, 0)
    records: list[dict[str, object]] = []
    counter = 0

    for d in range(days):
        day = base + timedelta(days=d)
        for _ in range(rows_per_day):
            counter += 1
            item, price = rng.choice(MENU)
            hour = rng.randint(6, 22)
            minute = rng.randint(0, 59)
            sold_at = day.replace(hour=hour, minute=minute, second=0)
            records.append(
                {
                    "txn_id": f"T{counter:06d}",
                    "branch_code": rng.choice(BRANCHES),
                    "item_name": item,
                    "qty": rng.randint(1, 4),
                    "unit_price": price,
                    "vat_rate": rng.choice([8, 10]),
                    "payment_method": rng.choice(PAYMENTS),
                    "sold_at": sold_at.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
    return records


def _bad_records() -> list[dict[str, object]]:
    """Các bản ghi lỗi cố ý để minh hoạ quarantine."""
    return [
        # món không có trong thực đơn
        {
            "txn_id": "BAD001",
            "branch_code": "Q1",
            "item_name": "Pizza",
            "qty": 1,
            "unit_price": 99000,
            "vat_rate": 10,
            "payment_method": "CASH",
            "sold_at": "2026-05-30 12:00:00",
        },
        # VAT sai (5%)
        {
            "txn_id": "BAD002",
            "branch_code": "CG",
            "item_name": "Phở bò",
            "qty": 2,
            "unit_price": 65000,
            "vat_rate": 5,
            "payment_method": "MOMO",
            "sold_at": "2026-05-30 13:00:00",
        },
        # thời gian hỏng
        {
            "txn_id": "BAD003",
            "branch_code": "TB",
            "item_name": "Trà đá",
            "qty": 1,
            "unit_price": 5000,
            "vat_rate": 8,
            "payment_method": "CARD",
            "sold_at": "hôm qua",
        },
        # chi nhánh không tồn tại
        {
            "txn_id": "BAD004",
            "branch_code": "ZZ",
            "item_name": "Cơm tấm",
            "qty": 1,
            "unit_price": 50000,
            "vat_rate": 10,
            "payment_method": "ZALOPAY",
            "sold_at": "2026-05-30 18:00:00",
        },
        # payment lạ
        {
            "txn_id": "BAD005",
            "branch_code": "HK",
            "item_name": "Nước mía",
            "qty": 1,
            "unit_price": 15000,
            "vat_rate": 8,
            "payment_method": "BITCOIN",
            "sold_at": "2026-05-30 19:00:00",
        },
        # qty <= 0
        {
            "txn_id": "BAD006",
            "branch_code": "Q1",
            "item_name": "Phở gà",
            "qty": 0,
            "unit_price": 60000,
            "vat_rate": 10,
            "payment_method": "CASH",
            "sold_at": "2026-05-30 20:00:00",
        },
        # trùng id với T000001 (sẽ bị dedupe)
        {
            "txn_id": "T000001",
            "branch_code": "Q1",
            "item_name": "Phở bò",
            "qty": 1,
            "unit_price": 65000,
            "vat_rate": 10,
            "payment_method": "CASH",
            "sold_at": "2026-05-30 09:00:00",
        },
    ]


def _write_csv(path: Path, records: list[dict[str, object]]) -> None:
    fields = list(records[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def _write_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh dữ liệu POS mẫu PhởViệt")
    parser.add_argument("--out", type=Path, default=Path("data"))
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--rows", type=int, default=400, help="Số dòng/ngày")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    records = _build_records(args.days, args.rows, args.seed)
    bad = _bad_records()

    # Chia: nửa đầu -> CSV, nửa sau -> JSONL; rải bad vào cả hai.
    mid = len(records) // 2
    csv_records = records[:mid] + bad[:4]
    jsonl_records = records[mid:] + bad[4:]

    csv_path = args.out / "pos_chi_nhanh_csv.csv"
    jsonl_path = args.out / "pos_chi_nhanh_jsonl.jsonl"
    _write_csv(csv_path, csv_records)
    _write_jsonl(jsonl_path, jsonl_records)

    total = len(csv_records) + len(jsonl_records)
    print(
        f"Đã sinh {total} bản ghi ({len(bad)} bản lỗi cố ý)\n"
        f"  - CSV   : {csv_path} ({len(csv_records)} dòng)\n"
        f"  - JSONL : {jsonl_path} ({len(jsonl_records)} dòng)"
    )


if __name__ == "__main__":
    main()
