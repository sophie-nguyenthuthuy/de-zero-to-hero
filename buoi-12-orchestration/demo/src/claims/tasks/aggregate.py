"""Task 5 — AGGREGATE: tổng hợp báo cáo payout.

Sản phẩm:
  - payout_by_type:  tổng & số lượng claim theo loại bảo hiểm
  - payout_by_month: tổng theo tháng (claim_date YYYY-MM)
  - approval_rate:   tỉ lệ chấp thuận = #da_duyet / (#da_duyet + #tu_choi)
  - anomaly_summary: số claim bị gắn cờ, breakdown theo từng cờ
Pure function -> dict report (JSON-serializable).
"""
from __future__ import annotations

from collections import defaultdict


def _month(claim_date: str | None) -> str:
    if not claim_date:
        return "unknown"
    return str(claim_date)[:7]  # YYYY-MM


def aggregate_payouts(claims: list[dict]) -> dict:
    """Tổng hợp payout/approval/anomaly từ claims đã enrich + gắn cờ anomaly."""
    by_type_amount: dict[str, int] = defaultdict(int)
    by_type_count: dict[str, int] = defaultdict(int)
    by_month_amount: dict[str, int] = defaultdict(int)

    approved = 0
    rejected = 0
    anomaly_count = 0
    flag_breakdown: dict[str, int] = defaultdict(int)

    for c in claims:
        t = c.get("insurance_type")
        amount = c.get("claim_amount") or 0
        by_type_amount[t] += amount
        by_type_count[t] += 1
        by_month_amount[_month(c.get("claim_date"))] += amount

        status = c.get("status")
        if status == "da_duyet":
            approved += 1
        elif status == "tu_choi":
            rejected += 1

        if c.get("is_anomaly"):
            anomaly_count += 1
            for flag in c.get("anomaly_flags", []):
                flag_breakdown[flag] += 1

    decided = approved + rejected
    approval_rate = round(approved / decided, 4) if decided else 0.0

    payout_by_type = {
        t: {"total_amount": by_type_amount[t], "claim_count": by_type_count[t]}
        for t in sorted(by_type_amount)
    }

    return {
        "total_claims": len(claims),
        "total_payout": sum(by_type_amount.values()),
        "payout_by_type": payout_by_type,
        "payout_by_month": dict(sorted(by_month_amount.items())),
        "approval_rate": approval_rate,
        "approved_count": approved,
        "rejected_count": rejected,
        "anomaly_summary": {
            "anomaly_count": anomaly_count,
            "flag_breakdown": dict(sorted(flag_breakdown.items())),
        },
    }
