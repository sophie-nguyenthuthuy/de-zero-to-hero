"""Task 4 — ANOMALY: gắn cờ claim 'bất thường / fraud-ish'.

Ba loại cờ (mỗi claim có thể dính nhiều cờ):
  A1 amount_outlier:  amount > AVG(amount theo loại) * ANOMALY_AMOUNT_MULTIPLIER
  A2 high_frequency:  số claim của cùng policy_no trong batch >= HIGH_FREQUENCY_THRESHOLD
  A3 high_loss_ratio: loss_ratio >= HIGH_LOSS_RATIO

Trả về list claim đã enrich + field 'anomaly_flags' (list[str]) + 'is_anomaly' (bool).
Pure function — tính trung bình theo chính batch đầu vào.
"""
from __future__ import annotations

from collections import defaultdict

from ..config import (
    ANOMALY_AMOUNT_MULTIPLIER,
    HIGH_FREQUENCY_THRESHOLD,
    HIGH_LOSS_RATIO,
)


def _avg_amount_by_type(claims: list[dict]) -> dict[str, float]:
    sums: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for c in claims:
        t = c.get("insurance_type")
        sums[t] += c.get("claim_amount") or 0
        counts[t] += 1
    return {t: (sums[t] / counts[t]) for t in sums if counts[t]}


def detect_anomalies(enriched_claims: list[dict]) -> list[dict]:
    """Gắn cờ anomaly cho từng claim đã enrich. Trả về list mới."""
    avg_by_type = _avg_amount_by_type(enriched_claims)

    freq_by_policy: dict[str, int] = defaultdict(int)
    for c in enriched_claims:
        freq_by_policy[c.get("policy_no")] += 1

    out: list[dict] = []
    for c in enriched_claims:
        flags: list[str] = []
        amount = c.get("claim_amount") or 0
        avg = avg_by_type.get(c.get("insurance_type"), 0)

        # A1 amount outlier
        if avg and amount > avg * ANOMALY_AMOUNT_MULTIPLIER:
            flags.append("amount_outlier")

        # A2 high frequency
        if freq_by_policy.get(c.get("policy_no"), 0) >= HIGH_FREQUENCY_THRESHOLD:
            flags.append("high_frequency")

        # A3 high loss ratio
        lr = c.get("loss_ratio")
        if lr is not None and lr >= HIGH_LOSS_RATIO:
            flags.append("high_loss_ratio")

        row = dict(c)
        row["anomaly_flags"] = flags
        row["is_anomaly"] = bool(flags)
        out.append(row)

    return out
