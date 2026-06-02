"""Sinh dữ liệu mẫu: bảng claims (yêu cầu bồi thường) + policy dim.

Cố ý nhồi vào vài bản ghi BẨN và BẤT THƯỜNG để demo DQ gate + anomaly:
  - amount âm / bằng 0           -> DQ range fail
  - loại bảo hiểm sai            -> DQ schema fail
  - policy_no không tồn tại      -> DQ referential fail
  - amount cực lớn (>> trung bình) -> anomaly amount
  - 1 policy có nhiều claim       -> anomaly tần suất
Toàn bộ dùng stdlib (csv) để không phụ thuộc pandas.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

from .config import POLICY_DIM_FILE, RAW_CLAIMS_FILE, RAW_DIR

CLAIM_FIELDS = [
    "claim_id",
    "policy_no",
    "insurance_type",
    "claim_amount",
    "status",
    "claim_date",
]
POLICY_FIELDS = [
    "policy_no",
    "insurance_type",
    "sum_insured",
    "province",
    "customer_name",
]

# Policy dim "sạch" — nguồn tham chiếu (dim) để enrich + kiểm tra referential.
POLICY_DIM = [
    {"policy_no": "PL-001", "insurance_type": "xe", "sum_insured": 800_000_000, "province": "Hà Nội", "customer_name": "Nguyễn Văn An"},
    {"policy_no": "PL-002", "insurance_type": "suc_khoe", "sum_insured": 200_000_000, "province": "TP.HCM", "customer_name": "Trần Thị Bình"},
    {"policy_no": "PL-003", "insurance_type": "nha", "sum_insured": 1_500_000_000, "province": "Đà Nẵng", "customer_name": "Lê Văn Cường"},
    {"policy_no": "PL-004", "insurance_type": "xe", "sum_insured": 600_000_000, "province": "Hải Phòng", "customer_name": "Phạm Thị Dung"},
    {"policy_no": "PL-005", "insurance_type": "suc_khoe", "sum_insured": 300_000_000, "province": "Cần Thơ", "customer_name": "Hoàng Văn Em"},
]


def build_clean_claims() -> list[dict]:
    """Tập claim 'sạch' điển hình — dùng làm xương sống cho fixture/test."""
    return [
        {"claim_id": "CLM-1001", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": 50_000_000, "status": "cho_duyet", "claim_date": "2026-05-02"},
        {"claim_id": "CLM-1002", "policy_no": "PL-002", "insurance_type": "suc_khoe", "claim_amount": 20_000_000, "status": "da_duyet", "claim_date": "2026-05-03"},
        {"claim_id": "CLM-1003", "policy_no": "PL-003", "insurance_type": "nha", "claim_amount": 120_000_000, "status": "da_duyet", "claim_date": "2026-05-05"},
        {"claim_id": "CLM-1004", "policy_no": "PL-004", "insurance_type": "xe", "claim_amount": 45_000_000, "status": "tu_choi", "claim_date": "2026-05-06"},
        {"claim_id": "CLM-1005", "policy_no": "PL-005", "insurance_type": "suc_khoe", "claim_amount": 18_000_000, "status": "da_duyet", "claim_date": "2026-05-07"},
    ]


def build_dirty_claims() -> list[dict]:
    """Các bản ghi BẨN/BẤT THƯỜNG cố ý để demo DQ gate + anomaly."""
    return [
        # amount âm -> DQ range fail
        {"claim_id": "CLM-2001", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": -10_000_000, "status": "cho_duyet", "claim_date": "2026-05-08"},
        # amount = 0 -> DQ range fail
        {"claim_id": "CLM-2002", "policy_no": "PL-002", "insurance_type": "suc_khoe", "claim_amount": 0, "status": "cho_duyet", "claim_date": "2026-05-09"},
        # loại sai -> DQ schema fail
        {"claim_id": "CLM-2003", "policy_no": "PL-003", "insurance_type": "du_lich", "claim_amount": 30_000_000, "status": "cho_duyet", "claim_date": "2026-05-10"},
        # policy không tồn tại -> DQ referential fail
        {"claim_id": "CLM-2004", "policy_no": "PL-999", "insurance_type": "xe", "claim_amount": 25_000_000, "status": "cho_duyet", "claim_date": "2026-05-11"},
        # amount cực lớn -> anomaly amount (vẫn hợp lệ schema)
        {"claim_id": "CLM-2005", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": 750_000_000, "status": "cho_duyet", "claim_date": "2026-05-12"},
        # policy PL-005 dồn nhiều claim -> anomaly tần suất
        {"claim_id": "CLM-2006", "policy_no": "PL-005", "insurance_type": "suc_khoe", "claim_amount": 19_000_000, "status": "cho_duyet", "claim_date": "2026-05-13"},
        {"claim_id": "CLM-2007", "policy_no": "PL-005", "insurance_type": "suc_khoe", "claim_amount": 21_000_000, "status": "cho_duyet", "claim_date": "2026-05-14"},
        {"claim_id": "CLM-2008", "policy_no": "PL-005", "insurance_type": "suc_khoe", "claim_amount": 22_000_000, "status": "cho_duyet", "claim_date": "2026-05-15"},
    ]


def generate(seed: int = 42, include_dirty: bool = True) -> tuple[list[dict], list[dict]]:
    """Trả về (claims, policy_dim) dưới dạng list[dict]. Deterministic theo seed."""
    random.seed(seed)
    claims = build_clean_claims()
    if include_dirty:
        claims = claims + build_dirty_claims()
    return claims, list(POLICY_DIM)


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_files(include_dirty: bool = True) -> tuple[Path, Path]:
    """Ghi claims + policy dim ra CSV ở RAW_DIR. Trả về (claims_path, policy_path)."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    claims, policy = generate(include_dirty=include_dirty)
    _write_csv(RAW_CLAIMS_FILE, CLAIM_FIELDS, claims)
    _write_csv(POLICY_DIM_FILE, POLICY_FIELDS, policy)
    return RAW_CLAIMS_FILE, POLICY_DIM_FILE


if __name__ == "__main__":
    c, p = write_files()
    print(f"Đã sinh dữ liệu:\n  claims -> {c}\n  policy -> {p}")
