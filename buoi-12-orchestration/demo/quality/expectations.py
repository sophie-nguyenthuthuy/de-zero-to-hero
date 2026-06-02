"""Declarative DQ rules — phong cách Great Expectations 'lite', stdlib-only.

Vì môi trường course có thể KHÔNG cài great_expectations, ta định nghĩa
expectation suite dạng dict + một runner mỏng. Cùng triết lý GE/Soda:
mỗi expectation là 1 assertion khai báo trên cột, runner trả về kết quả.

`src/claims/tasks/validate.py` là implementation "thật" dùng trong pipeline;
file này là bản DECLARATIVE để dạy/đối chiếu và có thể map 1-1 sang GE/Soda.
"""
from __future__ import annotations

from src.claims.config import (
    CLAIM_STATUSES,
    INSURANCE_TYPES,
    MAX_CLAIM_AMOUNT,
    MIN_CLAIM_AMOUNT,
)

# Suite khai báo — tương ứng GE expectations / Soda checks.
CLAIMS_EXPECTATION_SUITE = [
    {"expectation": "expect_column_values_to_not_be_null", "column": "claim_id"},
    {"expectation": "expect_column_values_to_not_be_null", "column": "policy_no"},
    {
        "expectation": "expect_column_values_to_be_in_set",
        "column": "insurance_type",
        "value_set": list(INSURANCE_TYPES),
    },
    {
        "expectation": "expect_column_values_to_be_in_set",
        "column": "status",
        "value_set": list(CLAIM_STATUSES),
    },
    {
        "expectation": "expect_column_values_to_be_between",
        "column": "claim_amount",
        "min_value": MIN_CLAIM_AMOUNT,
        "max_value": MAX_CLAIM_AMOUNT,
    },
    {"expectation": "expect_column_values_to_be_unique", "column": "claim_id"},
]

# Tương đương Soda (tham khảo) — checks.yml dạng:
#   checks for claims:
#     - missing_count(claim_id) = 0
#     - missing_count(policy_no) = 0
#     - invalid_count(insurance_type) = 0:
#         valid values: [xe, suc_khoe, nha]
#     - invalid_count(status) = 0:
#         valid values: [cho_duyet, da_duyet, tu_choi]
#     - min(claim_amount) > 0
#     - max(claim_amount) <= 5000000000
#     - duplicate_count(claim_id) = 0


def _apply(exp: dict, rows: list[dict]) -> dict:
    col = exp.get("column")
    name = exp["expectation"]
    unexpected: list = []

    for r in rows:
        v = r.get(col)
        if name == "expect_column_values_to_not_be_null":
            ok = v is not None and str(v).strip() != ""
        elif name == "expect_column_values_to_be_in_set":
            ok = v in exp["value_set"]
        elif name == "expect_column_values_to_be_between":
            ok = isinstance(v, int) and exp["min_value"] <= v <= exp["max_value"]
        elif name == "expect_column_values_to_be_unique":
            ok = True  # xử lý riêng bên dưới
        else:
            ok = True
        if not ok:
            unexpected.append(r.get("claim_id", v))

    if name == "expect_column_values_to_be_unique":
        seen, dups = set(), []
        for r in rows:
            v = r.get(col)
            if v in seen:
                dups.append(v)
            seen.add(v)
        unexpected = dups

    return {
        "expectation": name,
        "column": col,
        "success": len(unexpected) == 0,
        "unexpected_count": len(unexpected),
        "unexpected_sample": unexpected[:5],
    }


def run_suite(rows: list[dict], suite: list[dict] | None = None) -> dict:
    """Chạy suite expectations -> kết quả tổng hợp (giống GE validation result)."""
    suite = suite or CLAIMS_EXPECTATION_SUITE
    results = [_apply(exp, rows) for exp in suite]
    return {
        "success": all(r["success"] for r in results),
        "evaluated_expectations": len(results),
        "successful_expectations": sum(1 for r in results if r["success"]),
        "results": results,
    }


if __name__ == "__main__":
    import json

    from src.claims.generate_claims import generate

    claims, _ = generate()
    print(json.dumps(run_suite(claims), ensure_ascii=False, indent=2))
