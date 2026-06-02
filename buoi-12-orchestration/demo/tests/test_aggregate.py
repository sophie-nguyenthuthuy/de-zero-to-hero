"""Test aggregate: payout theo loại/tháng, approval_rate, anomaly summary (exact)."""
from claims.tasks.aggregate import aggregate_payouts
from claims.tasks.anomaly import detect_anomalies
from claims.tasks.enrich import enrich_claims
from tests.fixtures import POLICY_DIM, clean_claims


def _pipeline(claims):
    return aggregate_payouts(detect_anomalies(enrich_claims(claims, POLICY_DIM)))


def test_payout_by_type_exact():
    report = _pipeline(clean_claims())
    # clean_claims: xe = 50tr + 40tr = 90tr (2 claim); suc_khoe = 20+22+18 = 60tr (3 claim)
    assert report["payout_by_type"]["xe"] == {"total_amount": 90_000_000, "claim_count": 2}
    assert report["payout_by_type"]["suc_khoe"] == {"total_amount": 60_000_000, "claim_count": 3}
    assert report["total_payout"] == 150_000_000
    assert report["total_claims"] == 5


def test_approval_rate_exact():
    report = _pipeline(clean_claims())
    # da_duyet=3 (C2,C3,C5), tu_choi=1 (C4); cho_duyet=1 (C1) không tính mẫu số.
    # approval_rate = 3 / (3+1) = 0.75
    assert report["approved_count"] == 3
    assert report["rejected_count"] == 1
    assert report["approval_rate"] == 0.75


def test_payout_by_month_exact():
    report = _pipeline(clean_claims())
    # Tất cả trong 2026-05.
    assert report["payout_by_month"] == {"2026-05": 150_000_000}


def test_anomaly_summary_present():
    report = _pipeline(clean_claims())
    assert "anomaly_summary" in report
    assert report["anomaly_summary"]["anomaly_count"] == 0
    assert report["anomaly_summary"]["flag_breakdown"] == {}


def test_anomaly_summary_counts_flags():
    # Nhiều claim xe nhỏ + 1 claim outlier rất lớn -> amount_outlier vào summary.
    small = [
        {"claim_id": f"S{i}", "policy_no": "PL-001", "insurance_type": "xe",
         "claim_amount": 40_000_000, "status": "cho_duyet", "claim_date": "2026-05-01"}
        for i in range(6)
    ]
    big = {"claim_id": "BIG", "policy_no": "PL-001", "insurance_type": "xe",
           "claim_amount": 700_000_000, "status": "cho_duyet", "claim_date": "2026-05-20"}
    report = _pipeline(small + [big])
    # avg xe = (6*40tr + 700tr)/7 = 134.3tr; 700tr > 3*134.3tr = 402.9tr -> outlier.
    assert report["anomaly_summary"]["anomaly_count"] >= 1
    assert report["anomaly_summary"]["flag_breakdown"].get("amount_outlier", 0) >= 1
