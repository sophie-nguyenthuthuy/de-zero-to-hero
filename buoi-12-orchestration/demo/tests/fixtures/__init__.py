"""Fixtures dùng chung cho test pipeline claims."""
from __future__ import annotations

POLICY_DIM = [
    {"policy_no": "PL-001", "insurance_type": "xe", "sum_insured": 800_000_000, "province": "Hà Nội", "customer_name": "Nguyễn Văn An"},
    {"policy_no": "PL-002", "insurance_type": "suc_khoe", "sum_insured": 200_000_000, "province": "TP.HCM", "customer_name": "Trần Thị Bình"},
    {"policy_no": "PL-005", "insurance_type": "suc_khoe", "sum_insured": 300_000_000, "province": "Cần Thơ", "customer_name": "Hoàng Văn Em"},
]


def clean_claims() -> list[dict]:
    """5 claim sạch, gate PASS (0% lỗi)."""
    return [
        {"claim_id": "C1", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": 50_000_000, "status": "cho_duyet", "claim_date": "2026-05-02"},
        {"claim_id": "C2", "policy_no": "PL-002", "insurance_type": "suc_khoe", "claim_amount": 20_000_000, "status": "da_duyet", "claim_date": "2026-05-03"},
        {"claim_id": "C3", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": 40_000_000, "status": "da_duyet", "claim_date": "2026-05-05"},
        {"claim_id": "C4", "policy_no": "PL-002", "insurance_type": "suc_khoe", "claim_amount": 22_000_000, "status": "tu_choi", "claim_date": "2026-05-06"},
        {"claim_id": "C5", "policy_no": "PL-005", "insurance_type": "suc_khoe", "claim_amount": 18_000_000, "status": "da_duyet", "claim_date": "2026-05-07"},
    ]


def dirty_claims() -> list[dict]:
    """4 sạch + 4 bẩn = 50% lỗi -> gate FAIL (vượt ngưỡng 15%)."""
    good = clean_claims()[:4]
    bad = [
        {"claim_id": "B1", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": -5_000_000, "status": "cho_duyet", "claim_date": "2026-05-08"},  # range
        {"claim_id": "B2", "policy_no": "PL-002", "insurance_type": "du_lich", "claim_amount": 10_000_000, "status": "cho_duyet", "claim_date": "2026-05-09"},  # schema
        {"claim_id": "B3", "policy_no": "PL-999", "insurance_type": "xe", "claim_amount": 10_000_000, "status": "cho_duyet", "claim_date": "2026-05-10"},  # referential
        {"claim_id": "", "policy_no": "PL-001", "insurance_type": "xe", "claim_amount": 10_000_000, "status": "cho_duyet", "claim_date": "2026-05-11"},  # null id
    ]
    return good + bad
