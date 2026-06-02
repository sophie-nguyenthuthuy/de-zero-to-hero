"""Test logic risk score + banding (khẳng định chính xác)."""

from __future__ import annotations

from credit_risk.features.risk_score import (
    HIGH_THRESHOLD,
    LOW_THRESHOLD,
    add_risk_score,
    band_of,
)


def test_band_of_thresholds():
    assert band_of(0.0) == "LOW"
    assert band_of(LOW_THRESHOLD - 0.0001) == "LOW"
    assert band_of(LOW_THRESHOLD) == "MEDIUM"
    assert band_of(HIGH_THRESHOLD - 0.0001) == "MEDIUM"
    assert band_of(HIGH_THRESHOLD) == "HIGH"
    assert band_of(1.0) == "HIGH"


def test_risk_score_low_profile(spark):
    # Hồ sơ TỐT: income_risk thấp, CIC cao, không quá hạn, util thấp, no default.
    rows = [(1, 0.1, 800, 0, 0.1, 0)]
    cols = [
        "customer_id",
        "income_risk",
        "bureau_score",
        "max_days_past_due",
        "avg_utilization",
        "ever_default",
    ]
    df = spark.createDataFrame(rows, cols)
    out = add_risk_score(df).collect()[0]

    # bureau_risk = 1 - (800-300)/550 = 1 - 0.9090.. = 0.0909..
    # raw = .30*0.1 + .25*0.0909 + .20*0 + .15*0.1 + .10*0
    #     = 0.03 + 0.022727 + 0 + 0.015 + 0 = 0.067727 -> round 4 = 0.0677
    assert abs(out["risk_score"] - 0.0677) < 1e-4
    assert out["risk_band"] == "LOW"


def test_risk_score_high_profile(spark):
    # Hồ sơ XẤU: income_risk cao, CIC thấp, quá hạn nặng, util cao, từng default.
    rows = [(2, 0.9, 320, 120, 0.95, 1)]
    cols = [
        "customer_id",
        "income_risk",
        "bureau_score",
        "max_days_past_due",
        "avg_utilization",
        "ever_default",
    ]
    df = spark.createDataFrame(rows, cols)
    out = add_risk_score(df).collect()[0]

    # bureau_risk = 1 - (320-300)/550 = 1 - 0.03636 = 0.96363
    # dpd_risk = min(120/90,1)=1 ; util=0.95 ; default=1
    # raw = .30*0.9 + .25*0.96363 + .20*1 + .15*0.95 + .10*1
    #     = 0.27 + 0.240909 + 0.20 + 0.1425 + 0.10 = 0.953409 -> 0.9534
    assert abs(out["risk_score"] - 0.9534) < 1e-4
    assert out["risk_band"] == "HIGH"


def test_risk_score_handles_nulls(spark):
    # Khách thiếu dữ liệu (null) -> coalesce mặc định, không lỗi.
    rows = [(3, None, None, None, None, None)]
    df = spark.createDataFrame(
        rows,
        "customer_id int, income_risk double, bureau_score int, "
        "max_days_past_due int, avg_utilization double, ever_default int",
    )
    out = add_risk_score(df).collect()[0]
    # income=0.5, bureau default 650 -> risk = 1-(650-300)/550 = 0.3636
    # raw = .30*0.5 + .25*0.3636 = 0.15 + 0.090909 = 0.240909 -> 0.2409
    assert abs(out["risk_score"] - 0.2409) < 1e-4
    assert out["risk_band"] == "LOW"
