"""SILVER — làm sạch, ép kiểu, chuẩn hoá, dedupe + MERGE upsert theo listing_id.

Điểm nhấn của tầng này:
  * loại record bẩn (giá<=0, diện tích<=0)
  * chuẩn hoá tên quận ("quan 1","Q.1" -> "Quận 1") và trạng thái (-> con/sold)
  * thêm cột partition `month` -> bảng silver partition theo (province, month)
  * MERGE/UPSERT theo listing_id: tin xuất hiện nhiều ngày chỉ còn bản MỚI NHẤT
    (Iceberg: MERGE INTO ... ACID; DuckDB fallback: transforms.merge_upsert)

Để minh hoạ upsert rõ ràng, ta nạp silver theo 2 đợt: nửa batch đầu (ngày sớm) rồi
nửa sau (ngày muộn). Đợt sau UPDATE các listing_id đã có.
"""

from __future__ import annotations

from loguru import logger

from lakehouse import transforms
from lakehouse.config import CONFIG
from lakehouse.engine import Engine, get_engine


def run(engine: Engine | None = None) -> None:
    engine = engine or get_engine()
    logger.info("SILVER bắt đầu (engine={})", engine.name)

    bronze = engine.read_bronze("listings")
    if bronze.empty:
        raise RuntimeError("bronze.listings rỗng — chạy bronze trước.")

    cleaned = transforms.clean_listings(bronze)
    n_raw, n_clean = len(bronze), len(cleaned)
    logger.info("Làm sạch: {} -> {} dòng (loại {} record bẩn)", n_raw, n_clean, n_raw - n_clean)

    # chia 2 đợt theo crawl_date để DEMO MERGE upsert
    dates = sorted(cleaned["crawl_date"].unique())
    if len(dates) >= 2:
        mid = dates[len(dates) // 2]
        batch1 = cleaned[cleaned["crawl_date"] < mid]
        batch2 = cleaned[cleaned["crawl_date"] >= mid]
    else:
        batch1, batch2 = cleaned, cleaned.iloc[0:0]

    # batch1: clean trong batch rồi upsert (insert)
    engine.upsert_silver(transforms.dedupe_latest(batch1), "listings", keys=["listing_id"])
    # batch2: upsert -> UPDATE các listing_id trùng, INSERT cái mới
    if not batch2.empty:
        engine.upsert_silver(transforms.dedupe_latest(batch2), "listings", keys=["listing_id"])

    final = engine.read_silver("listings")
    n_unique = final["listing_id"].nunique()
    assert len(final) == n_unique, "Silver còn trùng listing_id — MERGE/dedupe sai!"
    logger.success(
        "SILVER xong: {} dòng, {} listing_id duy nhất, partition (province, month)",
        len(final),
        n_unique,
    )


if __name__ == "__main__":
    CONFIG.ensure_dirs()
    run()
