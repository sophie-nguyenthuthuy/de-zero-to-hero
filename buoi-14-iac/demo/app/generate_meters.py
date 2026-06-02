"""Sinh dữ liệu chỉ số công-tơ điện VN giả lập (CSV) cho demo/test.

Chạy: python generate_meters.py 1000 > meters.csv
"""

from __future__ import annotations

import csv
import random
import sys
from datetime import datetime, timedelta, timezone

TINH = [
    "Hà Nội",
    "Hồ Chí Minh",
    "Đà Nẵng",
    "Hải Phòng",
    "Cần Thơ",
    "Bình Dương",
    "Đồng Nai",
    "Khánh Hòa",
    "Nghệ An",
    "Lâm Đồng",
]

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Phan", "Vũ", "Đặng", "Bùi", "Đỗ"]
TEN = ["An", "Bình", "Cường", "Dũng", "Hà", "Hương", "Linh", "Minh", "Nam", "Trang"]


def gen_rows(n: int, seed: int = 42) -> list[dict]:
    """Sinh n bản ghi công-tơ ngẫu nhiên có seed (tái lập được)."""
    rng = random.Random(seed)
    base = datetime(2026, 6, 1, tzinfo=timezone.utc)
    rows = []
    for i in range(n):
        tinh = rng.choice(TINH)
        cust = f"{rng.choice(HO)} {rng.choice(TEN)}"
        ts = base + timedelta(minutes=rng.randint(0, 60 * 24 * 30))
        rows.append(
            {
                "meter_id": f"CT-{tinh[:2].upper()}-{100000 + i}",
                "customer": cust,
                "tinh": tinh,
                "kwh": round(rng.uniform(10, 950), 2),
                "timestamp": ts.isoformat(),
            }
        )
    return rows


def main(argv: list[str]) -> int:
    n = int(argv[1]) if len(argv) > 1 else 100
    rows = gen_rows(n)
    writer = csv.DictWriter(
        sys.stdout,
        fieldnames=["meter_id", "customer", "tinh", "kwh", "timestamp"],
    )
    writer.writeheader()
    writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
