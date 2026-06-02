"""Feature từ transactions bằng WINDOW FUNCTIONS.

Minh hoạ Buổi 9:
- Window.partitionBy(account).orderBy(day): khung "rolling" theo ngày.
- rangeBetween(-(N-1), 0): cửa sổ TRƯỢT theo GIÁ TRỊ của cột order (ngày),
  gồm cả ngày hiện tại và (N-1) ngày trước -> tổng/đếm trong N ngày gần nhất.
  (Khác rowsBetween: rangeBetween dựa trên giá trị, rowsBetween dựa trên số dòng.)
- rowsBetween(unboundedPreceding, currentRow): running total (luỹ kế) theo từng dòng.

Tất cả là transform thuần df->df để unit-test khẳng định chính xác.
"""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.window import Window


def add_rolling_features(
    txn: DataFrame,
    short_days: int = 30,
    long_days: int = 90,
) -> DataFrame:
    """Thêm cột rolling theo từng account_id, sắp xếp theo txn_day.

    Output (giữ nguyên grain transaction):
      - roll_{short}_spend / roll_{long}_spend   : tổng amount trong cửa sổ N ngày
      - roll_{short}_count / roll_{long}_count   : số giao dịch trong cửa sổ N ngày
      - running_total                            : luỹ kế amount theo dòng (running total)
      - running_avg_amount                       : trung bình luỹ kế amount
    """
    # rangeBetween hoạt động trên cột order kiểu số (txn_day) — đơn vị là "ngày".
    base = Window.partitionBy("account_id").orderBy("txn_day")
    w_short = base.rangeBetween(-(short_days - 1), 0)
    w_long = base.rangeBetween(-(long_days - 1), 0)
    # running: từ đầu partition đến dòng hiện tại (theo thứ tự dòng)
    w_run = base.rowsBetween(Window.unboundedPreceding, Window.currentRow)

    return (
        txn.withColumn(f"roll_{short_days}_spend", F.sum("amount").over(w_short))
        .withColumn(f"roll_{short_days}_count", F.count("*").over(w_short))
        .withColumn(f"roll_{long_days}_spend", F.sum("amount").over(w_long))
        .withColumn(f"roll_{long_days}_count", F.count("*").over(w_long))
        .withColumn("running_total", F.sum("amount").over(w_run))
        .withColumn("running_avg_amount", F.avg("amount").over(w_run))
    )


def aggregate_account_features(
    txn: DataFrame,
    short_days: int = 30,
    long_days: int = 90,
) -> DataFrame:
    """Gộp về grain ACCOUNT: lấy snapshot rolling tại giao dịch GẦN NHẤT của account.

    Dùng row_number theo txn_day giảm dần để lấy "ảnh chụp" mới nhất —
    chính là feature đại diện cho account ở thời điểm hiện tại.
    """
    rolled = add_rolling_features(txn, short_days, long_days)
    w_latest = Window.partitionBy("account_id").orderBy(
        F.col("txn_day").desc(), F.col("txn_id").desc()
    )
    latest = (
        rolled.withColumn("_rn", F.row_number().over(w_latest))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )

    # tổng hợp toàn lịch sử (không cửa sổ) cho vài feature tổng quát
    totals = txn.groupBy("account_id").agg(
        F.sum("amount").alias("lifetime_amount"),
        F.count("*").alias("lifetime_txn_count"),
        F.avg("amount").alias("avg_txn_amount"),
        F.sum(F.when(F.col("txn_type") == "withdrawal", F.col("amount")).otherwise(0)).alias(
            "total_withdrawal"
        ),
        F.sum(F.when(F.col("txn_type") == "deposit", F.col("amount")).otherwise(0)).alias(
            "total_deposit"
        ),
    )

    return latest.select(
        "account_id",
        f"roll_{short_days}_spend",
        f"roll_{short_days}_count",
        f"roll_{long_days}_spend",
        f"roll_{long_days}_count",
        "running_total",
        "running_avg_amount",
    ).join(totals, on="account_id", how="inner")
