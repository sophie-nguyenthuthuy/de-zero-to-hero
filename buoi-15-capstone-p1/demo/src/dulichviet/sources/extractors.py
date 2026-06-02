"""Trích xuất đa định dạng -> pandas DataFrame thô (chuẩn bị cho bronze).

Mỗi extractor đọc đúng định dạng gốc (CSV/JSON/JSONL) và trả về DataFrame
*as-is* (chưa làm sạch). Việc làm sạch là của silver.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def read_csv(path: Path) -> pd.DataFrame:
    # dtype=str để giữ nguyên dữ liệu thô, kể cả "NaN" rác trong cột số.
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[])


def read_json_array(path: Path) -> pd.DataFrame:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} không phải JSON mảng object")
    return pd.DataFrame(data)


def read_jsonl(path: Path) -> pd.DataFrame:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return pd.DataFrame(rows)


def read_partner_feed(path: Path) -> pd.DataFrame:
    """Feed đối tác lồng nhau -> phẳng hoá danh sách offers, gắn metadata partner."""
    data = json.loads(path.read_text(encoding="utf-8"))
    partner = data.get("partner")
    generated_at = data.get("generated_at")
    offers = data.get("offers", [])
    df = pd.DataFrame(offers)
    df["partner"] = partner
    df["generated_at"] = generated_at
    return df


# Map nguồn -> (tên file, hàm đọc)
EXTRACTORS: dict[str, tuple[str, object]] = {
    "bookings": ("bookings.csv", read_csv),
    "inventory": ("inventory.json", read_json_array),
    "customers": ("customers.csv", read_csv),
    "reviews": ("reviews.jsonl", read_jsonl),
    "payments": ("payments.csv", read_csv),
    "partner_feed": ("partner_feed.json", read_partner_feed),
}


def extract_all(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Đọc tất cả nguồn trong raw_dir -> map tên -> DataFrame."""
    out: dict[str, pd.DataFrame] = {}
    for name, (fname, reader) in EXTRACTORS.items():
        path = raw_dir / fname
        if not path.exists():
            raise FileNotFoundError(f"Thiếu nguồn {name}: {path}")
        out[name] = reader(path)  # type: ignore[operator]
    return out
