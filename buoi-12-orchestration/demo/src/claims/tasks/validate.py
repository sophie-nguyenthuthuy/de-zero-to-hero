"""Task 2 — VALIDATE (DQ GATE): kiểm tra chất lượng dữ liệu.

Các luật (declarative, xem thêm quality/expectations.py):
  R1 schema:      đủ cột, insurance_type & status thuộc tập hợp lệ
  R2 range:       MIN_CLAIM_AMOUNT <= claim_amount <= MAX_CLAIM_AMOUNT (không âm/0)
  R3 not-null:    claim_id, policy_no không rỗng
  R4 referential: policy_no tồn tại trong policy dim
  R5 unique:      claim_id không trùng

Trả về ValidationReport. KHÔNG tự ý raise theo từng dòng — gom lại rồi:
  - assert_gate(): RAISE DataQualityError nếu tỉ lệ lỗi > ngưỡng (hard-fail).
  - DAG/run_local dựa vào report.passed để rẽ nhánh quarantine.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import (
    CLAIM_STATUSES,
    INSURANCE_TYPES,
    MAX_BAD_RECORD_RATIO,
    MAX_CLAIM_AMOUNT,
    MIN_CLAIM_AMOUNT,
)

REQUIRED_FIELDS = ("claim_id", "policy_no", "insurance_type", "claim_amount", "status")


class DataQualityError(Exception):
    """Ném ra khi DQ gate hard-fail (tỉ lệ bản ghi lỗi vượt ngưỡng)."""


@dataclass
class ValidationReport:
    total: int = 0
    valid_rows: list[dict] = field(default_factory=list)
    bad_rows: list[dict] = field(default_factory=list)  # mỗi dict có thêm _errors
    rule_failures: dict[str, int] = field(default_factory=dict)

    @property
    def bad_count(self) -> int:
        return len(self.bad_rows)

    @property
    def bad_ratio(self) -> float:
        return (self.bad_count / self.total) if self.total else 0.0

    @property
    def passed(self) -> bool:
        """DQ gate đạt nếu tỉ lệ lỗi <= ngưỡng cấu hình."""
        return self.bad_ratio <= MAX_BAD_RECORD_RATIO

    def _bump(self, rule: str) -> None:
        self.rule_failures[rule] = self.rule_failures.get(rule, 0) + 1

    def assert_gate(self) -> "ValidationReport":
        """Hard-fail: raise nếu gate không đạt. Dùng cho luồng 'fail loud'."""
        if not self.passed:
            raise DataQualityError(
                f"DQ gate FAIL: {self.bad_count}/{self.total} bản ghi lỗi "
                f"(ratio={self.bad_ratio:.2%} > ngưỡng {MAX_BAD_RECORD_RATIO:.0%}). "
                f"Chi tiết luật: {self.rule_failures}"
            )
        return self


def validate_claims(claims: list[dict], policy_dim: list[dict]) -> ValidationReport:
    """Chạy toàn bộ luật DQ trên claims, tham chiếu policy_dim. Pure function."""
    report = ValidationReport(total=len(claims))
    valid_policies = {p["policy_no"] for p in policy_dim}
    seen_ids: set[str] = set()

    for row in claims:
        errors: list[str] = []

        # R1 schema — đủ cột
        missing = [f for f in REQUIRED_FIELDS if f not in row]
        if missing:
            errors.append(f"missing_fields:{missing}")
            report._bump("R1_schema")

        # R3 not-null trước (cần claim_id/policy_no cho các luật sau)
        claim_id = (row.get("claim_id") or "").strip()
        policy_no = (row.get("policy_no") or "").strip()
        if not claim_id:
            errors.append("null:claim_id")
            report._bump("R3_not_null")
        if not policy_no:
            errors.append("null:policy_no")
            report._bump("R3_not_null")

        # R1 schema — enum hợp lệ
        if row.get("insurance_type") not in INSURANCE_TYPES:
            errors.append(f"bad_insurance_type:{row.get('insurance_type')}")
            report._bump("R1_schema")
        if row.get("status") not in CLAIM_STATUSES:
            errors.append(f"bad_status:{row.get('status')}")
            report._bump("R1_schema")

        # R2 range — amount > 0 và <= trần
        amount = row.get("claim_amount")
        if not isinstance(amount, int) or amount < MIN_CLAIM_AMOUNT or amount > MAX_CLAIM_AMOUNT:
            errors.append(f"out_of_range:claim_amount={amount}")
            report._bump("R2_range")

        # R4 referential — policy tồn tại
        if policy_no and policy_no not in valid_policies:
            errors.append(f"unknown_policy:{policy_no}")
            report._bump("R4_referential")

        # R5 unique — claim_id không trùng
        if claim_id:
            if claim_id in seen_ids:
                errors.append(f"duplicate_claim_id:{claim_id}")
                report._bump("R5_unique")
            seen_ids.add(claim_id)

        if errors:
            bad = dict(row)
            bad["_errors"] = errors
            report.bad_rows.append(bad)
        else:
            report.valid_rows.append(dict(row))

    return report
