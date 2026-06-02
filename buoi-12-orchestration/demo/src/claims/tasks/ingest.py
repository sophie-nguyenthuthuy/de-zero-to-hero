"""Task 1 — INGEST: đọc raw CSV -> staging records (list[dict]) đã chuẩn hoá kiểu.

Pure function: nhận đường dẫn, trả về list[dict]. Không side-effect ngoài đọc file.
"""
from __future__ import annotations

import csv
from pathlib import Path

from ..config import POLICY_DIM_FILE, RAW_CLAIMS_FILE

# Các cột số cần ép kiểu (raw CSV mọi thứ là string).
_NUMERIC_CLAIM = ("claim_amount",)
_NUMERIC_POLICY = ("sum_insured",)


def _coerce_int(value) -> int | None:
    """Ép về int; trả None nếu không parse được (giữ để validate bắt lỗi sau)."""
    if value is None:
        return None
    s = str(value).strip()
    if s == "":
        return None
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


def _read_csv(path: Path, numeric_cols: tuple[str, ...]) -> list[dict]:
    rows: list[dict] = []
    with Path(path).open("r", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for col in numeric_cols:
                if col in row:
                    row[col] = _coerce_int(row[col])
            rows.append(row)
    return rows


def ingest_claims(path: Path | str | None = None) -> list[dict]:
    """Đọc claims raw -> staging records. Ép kiểu số cho claim_amount."""
    return _read_csv(Path(path or RAW_CLAIMS_FILE), _NUMERIC_CLAIM)


def ingest_policy_dim(path: Path | str | None = None) -> list[dict]:
    """Đọc policy dim raw -> records. Ép kiểu số cho sum_insured."""
    return _read_csv(Path(path or POLICY_DIM_FILE), _NUMERIC_POLICY)
