"""Lõi LOGIC THUẦN của medallion — viết trên pandas, KHÔNG phụ thuộc Spark/MinIO/Trino.

Tách riêng để: (1) test nhanh không cần hạ tầng; (2) tái dùng cho cả đường DuckDB và
đường Spark (Spark driver chỉ orchestrate I/O + Iceberg, còn logic chuẩn hoá nằm ở đây
hoặc được biểu diễn lại bằng SQL tương đương).

Các hàm đều là pure function: nhận DataFrame -> trả DataFrame mới, không side effect.
"""

from __future__ import annotations

import re
import unicodedata

import pandas as pd

# ---------------------------------------------------------------------------
# Chuẩn hoá giá trị
# ---------------------------------------------------------------------------

_STATUS_MAP = {
    "con": "con",
    "còn": "con",
    "available": "con",
    "đã bán": "sold",
    "da ban": "sold",
    "sold": "sold",
}

# biến thể tên quận -> dạng chuẩn (có dấu, Title Case)
_DISTRICT_CANON = {
    "quan 1": "Quận 1",
    "q.1": "Quận 1",
    "quận 1": "Quận 1",
    "binh thanh": "Bình Thạnh",
    "q.bình thạnh": "Bình Thạnh",
    "bình thạnh": "Bình Thạnh",
    "cau giay": "Cầu Giấy",
    "cầu giấy": "Cầu Giấy",
}


def _strip_accents(s: str) -> str:
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def normalize_status(value: str | None) -> str:
    """Đưa trạng thái lẫn lộn về {'con','sold'}; rỗng/None -> 'con'."""
    if value is None:
        return "con"
    key = re.sub(r"\s+", " ", str(value).strip()).lower()
    return _STATUS_MAP.get(key, "con")


def standardize_district(value: str | None) -> str:
    """Chuẩn hoá tên quận: gộp khoảng trắng, map biến thể về dạng chuẩn.

    Nếu không khớp bảng map: Title Case và bỏ tiền tố 'q.'/'quan'.
    """
    if value is None:
        return "Không rõ"
    raw = re.sub(r"\s+", " ", str(value).strip())
    key = raw.lower()
    if key in _DISTRICT_CANON:
        return _DISTRICT_CANON[key]
    # thử khớp theo bản không dấu
    no_acc = _strip_accents(key)
    for k, v in _DISTRICT_CANON.items():
        if _strip_accents(k) == no_acc:
            return v
    return raw.title()


# ---------------------------------------------------------------------------
# SILVER: làm sạch + ép kiểu + dedupe
# ---------------------------------------------------------------------------

SILVER_COLUMNS = [
    "listing_id",
    "title",
    "property_type",
    "province",
    "district",
    "area_m2",
    "price_vnd",
    "bedrooms",
    "status",
    "agent_id",
    "crawl_date",
    "month",
]


def clean_listings(df: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch bronze -> dạng silver (chưa dedupe).

    - ép kiểu số cho area_m2/price_vnd/bedrooms
    - loại bản ghi giá <= 0 hoặc diện tích <= 0 (record bẩn)
    - chuẩn hoá district + status
    - thêm cột partition `month` = YYYY-MM từ crawl_date
    """
    out = df.copy()

    if "bedrooms" not in out.columns:
        out["bedrooms"] = 0
    out["area_m2"] = pd.to_numeric(out["area_m2"], errors="coerce")
    out["price_vnd"] = pd.to_numeric(out["price_vnd"], errors="coerce")
    out["bedrooms"] = pd.to_numeric(out["bedrooms"], errors="coerce").fillna(0).astype(int)

    # loại record bẩn
    out = out[(out["price_vnd"] > 0) & (out["area_m2"] > 0)].copy()

    out["district"] = out["district"].map(standardize_district)
    out["status"] = out["status"].map(normalize_status)
    out["price_vnd"] = out["price_vnd"].astype("int64")

    out["crawl_date"] = pd.to_datetime(out["crawl_date"]).dt.strftime("%Y-%m-%d")
    out["month"] = out["crawl_date"].str.slice(0, 7)

    # đảm bảo đủ cột
    for col in SILVER_COLUMNS:
        if col not in out.columns:
            out[col] = None
    return out[SILVER_COLUMNS].reset_index(drop=True)


def dedupe_latest(df: pd.DataFrame) -> pd.DataFrame:
    """Giữ BẢN MỚI NHẤT theo listing_id (crawl_date lớn nhất) — mô phỏng MERGE upsert.

    Đây chính là semantics của `MERGE ... WHEN MATCHED THEN UPDATE` trên Iceberg:
    cùng một listing_id xuất hiện nhiều ngày -> chỉ còn 1 dòng, là dòng mới nhất.
    """
    if df.empty:
        return df.copy()
    ordered = df.sort_values(["listing_id", "crawl_date"])
    return ordered.drop_duplicates(subset=["listing_id"], keep="last").reset_index(drop=True)


def merge_upsert(target: pd.DataFrame, source: pd.DataFrame) -> pd.DataFrame:
    """MERGE upsert: ghép target + source rồi giữ bản mới nhất theo listing_id.

    Tương đương SQL:
        MERGE INTO silver.listings t USING source s ON t.listing_id = s.listing_id
        WHEN MATCHED THEN UPDATE SET *
        WHEN NOT MATCHED THEN INSERT *
    (Với điều kiện source là batch mới hơn hoặc bằng.)
    """
    combined = pd.concat([target, source], ignore_index=True)
    return dedupe_latest(combined)


def build_silver(bronze_df: pd.DataFrame) -> pd.DataFrame:
    """Pipeline silver hoàn chỉnh: clean -> dedupe (upsert theo listing_id)."""
    return dedupe_latest(clean_listings(bronze_df))


# ---------------------------------------------------------------------------
# GOLD: tổng hợp
# ---------------------------------------------------------------------------


def gold_price_per_m2_by_district(silver: pd.DataFrame) -> pd.DataFrame:
    """Giá trung bình / m2 theo (tỉnh, quận)."""
    g = silver.copy()
    g["price_per_m2"] = g["price_vnd"] / g["area_m2"]
    out = (
        g.groupby(["province", "district"], as_index=False)
        .agg(
            n_listings=("listing_id", "count"),
            avg_price_per_m2=("price_per_m2", "mean"),
            avg_area_m2=("area_m2", "mean"),
        )
        .sort_values(["province", "avg_price_per_m2"], ascending=[True, False])
        .reset_index(drop=True)
    )
    out["avg_price_per_m2"] = out["avg_price_per_m2"].round(0).astype("int64")
    out["avg_area_m2"] = out["avg_area_m2"].round(1)
    return out


def gold_count_by_property_type(silver: pd.DataFrame) -> pd.DataFrame:
    """Số tin theo loại BĐS (toàn bộ)."""
    return (
        silver.groupby("property_type", as_index=False)
        .agg(n_listings=("listing_id", "count"))
        .sort_values("n_listings", ascending=False)
        .reset_index(drop=True)
    )


def gold_sold_ratio_by_province(silver: pd.DataFrame) -> pd.DataFrame:
    """Tỉ lệ đã bán theo tỉnh."""
    g = silver.copy()
    g["is_sold"] = (g["status"] == "sold").astype(int)
    out = g.groupby("province", as_index=False).agg(
        n_listings=("listing_id", "count"), n_sold=("is_sold", "sum")
    )
    out["sold_ratio"] = (out["n_sold"] / out["n_listings"]).round(3)
    return out.sort_values("sold_ratio", ascending=False).reset_index(drop=True)


def gold_price_volatility(price_history: pd.DataFrame) -> pd.DataFrame:
    """Biến động giá theo listing_id từ price_history (mức tăng/giảm trung bình %)."""
    if price_history.empty:
        return pd.DataFrame(
            columns=["listing_id", "n_changes", "avg_pct_change", "last_new_price_vnd"]
        )
    ph = price_history.copy()
    ph["old_price_vnd"] = pd.to_numeric(ph["old_price_vnd"], errors="coerce")
    ph["new_price_vnd"] = pd.to_numeric(ph["new_price_vnd"], errors="coerce")
    ph = ph[ph["old_price_vnd"] > 0]
    ph["pct_change"] = (ph["new_price_vnd"] - ph["old_price_vnd"]) / ph["old_price_vnd"] * 100
    ph = ph.sort_values(["listing_id", "change_date"])
    out = ph.groupby("listing_id", as_index=False).agg(
        n_changes=("pct_change", "count"),
        avg_pct_change=("pct_change", "mean"),
        last_new_price_vnd=("new_price_vnd", "last"),
    )
    out["avg_pct_change"] = out["avg_pct_change"].round(2)
    out["last_new_price_vnd"] = out["last_new_price_vnd"].astype("int64")
    return out.sort_values("avg_pct_change", ascending=False).reset_index(drop=True)
