"""UDF (Python) vs pandas_udf (vectorized) — cùng tính 1 risk sub-score.

Buổi 9 — tradeoff:
- UDF Python thường (udf): xử lý TỪNG DÒNG, dữ liệu phải serialize Python<->JVM
  qua từng row -> CHẬM, không tận dụng được tối ưu của Spark SQL.
- pandas_udf (Arrow, vectorized): Spark gửi cả 1 BATCH (pandas.Series) qua Arrow,
  hàm chạy vector hoá bằng pandas/numpy -> NHANH hơn nhiều, ít overhead serialize.
=> Khuyến nghị: ưu tiên hàm dựng sẵn của Spark SQL; nếu phải viết UDF,
   chọn pandas_udf. UDF Python thuần chỉ dùng khi logic không vector hoá được.

Cả hai cho RA CÙNG kết quả (được test trùng khớp) để minh hoạ tính tương đương.
"""

from __future__ import annotations

import pandas as pd
from pyspark.sql import functions as F
from pyspark.sql.functions import pandas_udf, udf
from pyspark.sql.types import DoubleType


def _income_score_py(income: float | None) -> float:
    """Sub-score theo thu nhập (0..1): thu nhập càng cao, rủi ro càng thấp.

    Logic thuần Python, dùng cho cả UDF lẫn pandas_udf để đảm bảo trùng kết quả.
    """
    if income is None:
        return 0.5
    # chuẩn hoá quanh ngưỡng 20 triệu VND/tháng
    if income >= 50_000_000:
        return 0.1
    if income >= 20_000_000:
        return 0.3
    if income >= 10_000_000:
        return 0.6
    return 0.9


# ---- 1) UDF Python thuần: chạy từng dòng (chậm) ----
income_risk_udf = udf(_income_score_py, DoubleType())


# ---- 2) pandas_udf vectorized: chạy theo batch qua Arrow (nhanh) ----
@pandas_udf(DoubleType())
def income_risk_pandas_udf(income: pd.Series) -> pd.Series:
    """Vector hoá _income_score_py bằng pandas (cùng ngưỡng -> cùng kết quả)."""
    s = income.astype("float64")
    out = pd.Series(0.9, index=s.index, dtype="float64")
    out = out.mask(s >= 10_000_000, 0.6)
    out = out.mask(s >= 20_000_000, 0.3)
    out = out.mask(s >= 50_000_000, 0.1)
    out = out.mask(s.isna(), 0.5)
    return out


def add_income_risk(df, income_col: str = "monthly_income", use_pandas: bool = True):
    """Thêm cột income_risk. use_pandas=True dùng pandas_udf (khuyến nghị)."""
    fn = income_risk_pandas_udf if use_pandas else income_risk_udf
    return df.withColumn("income_risk", fn(F.col(income_col)))
