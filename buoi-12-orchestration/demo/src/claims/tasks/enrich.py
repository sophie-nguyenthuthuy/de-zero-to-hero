"""Task 3 — ENRICH: join claims (đã qua DQ) với policy dim.

Bổ sung: sum_insured, province, customer_name, loss_ratio (= amount/sum_insured).
Chỉ enrich các bản ghi hợp lệ (valid_rows) — bản ghi bẩn đã bị tách ra ở validate.
Pure function: list[dict] -> list[dict].
"""
from __future__ import annotations


def enrich_claims(valid_claims: list[dict], policy_dim: list[dict]) -> list[dict]:
    """Join theo policy_no, derive loss_ratio & province. Trả về list mới."""
    policy_index = {p["policy_no"]: p for p in policy_dim}
    enriched: list[dict] = []

    for row in valid_claims:
        policy = policy_index.get(row["policy_no"])
        out = dict(row)
        if policy is None:
            # Về lý thuyết không xảy ra vì R4 đã lọc; phòng thủ vẫn gán mặc định.
            out.update(
                sum_insured=None,
                province=None,
                customer_name=None,
                loss_ratio=None,
            )
        else:
            sum_insured = policy.get("sum_insured") or 0
            amount = row.get("claim_amount") or 0
            loss_ratio = round(amount / sum_insured, 4) if sum_insured else None
            out.update(
                sum_insured=sum_insured,
                province=policy.get("province"),
                customer_name=policy.get("customer_name"),
                loss_ratio=loss_ratio,
            )
        enriched.append(out)

    return enriched
