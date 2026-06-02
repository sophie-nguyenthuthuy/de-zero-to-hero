"""Rule-based risk score (PD-ish) + risk band LOW/MEDIUM/HIGH.

Đây KHÔNG phải mô hình PD thống kê thật, mà là điểm rủi ro theo luật (rule-based)
để minh hoạ cách kết hợp feature thành điểm 0..1 rồi phân band.

Công thức (trọng số cộng dồn, kẹp [0,1]):
  risk = 0.30*income_risk
       + 0.25*bureau_risk        (điểm CIC thấp -> rủi ro cao)
       + 0.20*dpd_risk           (max DPD cao -> rủi ro cao)
       + 0.15*utilization_risk   (đã trả ít -> rủi ro cao)
       + 0.10*default_flag       (từng default -> +0.10)

Band:  risk < 0.33 -> LOW ; 0.33..0.66 -> MEDIUM ; >= 0.66 -> HIGH.
Mọi transform thuần df->df.
"""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

LOW_THRESHOLD = 0.33
HIGH_THRESHOLD = 0.66


def _bureau_risk_col(score_col: str = "bureau_score"):
    """Chuẩn hoá điểm CIC 300..850 -> rủi ro 0..1 (điểm cao = rủi ro thấp)."""
    s = F.coalesce(F.col(score_col), F.lit(650))
    norm = (s - F.lit(300)) / F.lit(850 - 300)
    norm = F.when(norm < 0, F.lit(0.0)).when(norm > 1, F.lit(1.0)).otherwise(norm)
    return F.lit(1.0) - norm


def _dpd_risk_col(dpd_col: str = "max_days_past_due"):
    """DPD -> rủi ro: 0 ngày = 0.0, >=90 ngày = 1.0 (tuyến tính, kẹp)."""
    d = F.coalesce(F.col(dpd_col), F.lit(0))
    r = d / F.lit(90.0)
    return F.when(r > 1, F.lit(1.0)).when(r < 0, F.lit(0.0)).otherwise(r)


def add_risk_score(df: DataFrame) -> DataFrame:
    """Thêm cột risk_score (0..1) và risk_band.

    Yêu cầu df đã có: income_risk, bureau_score, max_days_past_due,
    avg_utilization, ever_default (các cột có thể null -> coalesce an toàn).
    """
    bureau_risk = _bureau_risk_col("bureau_score")
    dpd_risk = _dpd_risk_col("max_days_past_due")
    util_risk = F.coalesce(F.col("avg_utilization"), F.lit(0.0))
    util_risk = (
        F.when(util_risk > 1, F.lit(1.0)).when(util_risk < 0, F.lit(0.0)).otherwise(util_risk)
    )
    default_flag = F.coalesce(F.col("ever_default"), F.lit(0)).cast("double")
    income_risk = F.coalesce(F.col("income_risk"), F.lit(0.5))

    raw = (
        F.lit(0.30) * income_risk
        + F.lit(0.25) * bureau_risk
        + F.lit(0.20) * dpd_risk
        + F.lit(0.15) * util_risk
        + F.lit(0.10) * default_flag
    )
    score = F.when(raw > 1, F.lit(1.0)).when(raw < 0, F.lit(0.0)).otherwise(raw)

    return df.withColumn("risk_score", F.round(score, 4)).withColumn(
        "risk_band",
        F.when(F.col("risk_score") < LOW_THRESHOLD, F.lit("LOW"))
        .when(F.col("risk_score") < HIGH_THRESHOLD, F.lit("MEDIUM"))
        .otherwise(F.lit("HIGH")),
    )


def band_of(score: float) -> str:
    """Hàm phân band thuần Python (dùng trong test logic)."""
    if score < LOW_THRESHOLD:
        return "LOW"
    if score < HIGH_THRESHOLD:
        return "MEDIUM"
    return "HIGH"
