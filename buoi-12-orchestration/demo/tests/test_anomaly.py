"""Test anomaly detection: outlier amount, tần suất cao, loss_ratio cao."""
from claims.tasks.anomaly import detect_anomalies
from claims.tasks.enrich import enrich_claims
from tests.fixtures import POLICY_DIM


def _enriched(claims):
    return enrich_claims(claims, POLICY_DIM)


def test_amount_outlier_flagged():
    # 4 claim xe ~40-50tr + 1 claim 750tr (> 3x trung bình) -> outlier.
    claims = [
        {"claim_id": f"X{i}", "policy_no": "PL-001", "insurance_type": "xe",
         "claim_amount": amt, "status": "cho_duyet", "claim_date": "2026-05-01"}
        for i, amt in enumerate([40_000_000, 45_000_000, 42_000_000, 48_000_000])
    ]
    claims.append({"claim_id": "OUT", "policy_no": "PL-001", "insurance_type": "xe",
                   "claim_amount": 750_000_000, "status": "cho_duyet", "claim_date": "2026-05-01"})
    flagged = detect_anomalies(_enriched(claims))
    out = {c["claim_id"]: c for c in flagged}
    assert "amount_outlier" in out["OUT"]["anomaly_flags"]
    assert out["OUT"]["is_anomaly"] is True
    # Các claim bình thường không bị gắn cờ amount_outlier.
    assert "amount_outlier" not in out["X0"]["anomaly_flags"]


def test_high_frequency_flagged():
    # PL-005 có 3 claim (>= ngưỡng 3) -> high_frequency cho cả 3.
    claims = [
        {"claim_id": f"F{i}", "policy_no": "PL-005", "insurance_type": "suc_khoe",
         "claim_amount": 20_000_000, "status": "cho_duyet", "claim_date": "2026-05-01"}
        for i in range(3)
    ]
    flagged = detect_anomalies(_enriched(claims))
    assert all("high_frequency" in c["anomaly_flags"] for c in flagged)


def test_high_loss_ratio_flagged():
    # amount 180tr / sum_insured 200tr = 0.9 >= 0.8 -> high_loss_ratio.
    claims = [
        {"claim_id": "L1", "policy_no": "PL-002", "insurance_type": "suc_khoe",
         "claim_amount": 180_000_000, "status": "cho_duyet", "claim_date": "2026-05-01"},
    ]
    flagged = detect_anomalies(_enriched(claims))
    assert "high_loss_ratio" in flagged[0]["anomaly_flags"]


def test_clean_claims_no_anomaly():
    claims = [
        {"claim_id": "N1", "policy_no": "PL-001", "insurance_type": "xe",
         "claim_amount": 40_000_000, "status": "cho_duyet", "claim_date": "2026-05-01"},
        {"claim_id": "N2", "policy_no": "PL-002", "insurance_type": "suc_khoe",
         "claim_amount": 20_000_000, "status": "cho_duyet", "claim_date": "2026-05-01"},
    ]
    flagged = detect_anomalies(_enriched(claims))
    assert all(not c["is_anomaly"] for c in flagged)
