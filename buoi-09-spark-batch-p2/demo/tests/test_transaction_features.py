"""Test WINDOW functions — khẳng định CHÍNH XÁC tổng rolling trên DF tí hon.

Dùng cửa sổ ngắn 3 ngày để dễ tính tay.
"""

from __future__ import annotations

from credit_risk.features.transaction_features import add_rolling_features


def test_rolling_3day_spend_exact(spark):
    # 1 account, các giao dịch theo ngày. rangeBetween(-2,0) = cửa sổ 3 ngày
    # (ngày hiện tại + 2 ngày trước, tính theo GIÁ TRỊ txn_day).
    rows = [
        # (txn_id, account_id, txn_type, amount, txn_day)
        (1, 100, "deposit", 10, 1),
        (2, 100, "deposit", 20, 2),
        (3, 100, "deposit", 30, 3),
        (4, 100, "deposit", 40, 5),  # ngày 5: cửa sổ [3,5] -> gồm day3(30)+day5(40)
        (5, 100, "deposit", 50, 6),  # ngày 6: cửa sổ [4,6] -> day5(40)+day6(50)
    ]
    cols = ["txn_id", "account_id", "txn_type", "amount", "txn_day"]
    df = spark.createDataFrame(rows, cols)

    out = add_rolling_features(df, short_days=3, long_days=90)
    res = {r["txn_id"]: r for r in out.collect()}

    # rolling 3 ngày (theo giá trị txn_day):
    assert res[1]["roll_3_spend"] == 10  # [day -1..1] -> chỉ day1
    assert res[2]["roll_3_spend"] == 30  # day1+day2 = 10+20
    assert res[3]["roll_3_spend"] == 60  # day1+2+3 = 10+20+30
    assert res[4]["roll_3_spend"] == 70  # cửa sổ [3,5]: day3(30)+day5(40)
    assert res[5]["roll_3_spend"] == 90  # cửa sổ [4,6]: day5(40)+day6(50)

    # đếm trong cửa sổ 3 ngày
    assert res[3]["roll_3_count"] == 3
    assert res[4]["roll_3_count"] == 2  # day3 + day5
    assert res[5]["roll_3_count"] == 2  # day5 + day6


def test_running_total_exact(spark):
    rows = [
        (1, 100, "deposit", 10, 1),
        (2, 100, "deposit", 20, 2),
        (3, 100, "deposit", 30, 3),
    ]
    cols = ["txn_id", "account_id", "txn_type", "amount", "txn_day"]
    df = spark.createDataFrame(rows, cols)

    out = add_rolling_features(df, short_days=3, long_days=90)
    res = {r["txn_id"]: r for r in out.collect()}

    # running total = luỹ kế theo dòng
    assert res[1]["running_total"] == 10
    assert res[2]["running_total"] == 30
    assert res[3]["running_total"] == 60
    # running avg = (10)/1, (10+20)/2, (10+20+30)/3
    assert res[3]["running_avg_amount"] == 20.0


def test_window_isolated_per_account(spark):
    # 2 account khác nhau -> cửa sổ không "rò rỉ" qua nhau (partitionBy account).
    rows = [
        (1, 100, "deposit", 10, 1),
        (2, 100, "deposit", 20, 2),
        (3, 200, "deposit", 999, 1),
        (4, 200, "deposit", 1, 2),
    ]
    cols = ["txn_id", "account_id", "txn_type", "amount", "txn_day"]
    df = spark.createDataFrame(rows, cols)

    out = add_rolling_features(df, short_days=3, long_days=90)
    res = {r["txn_id"]: r for r in out.collect()}

    assert res[2]["running_total"] == 30  # account 100
    assert res[4]["running_total"] == 1000  # account 200 (999+1), độc lập
