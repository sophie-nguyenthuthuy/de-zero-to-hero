"""Sinh dữ liệu nguồn NhàTốt (proptech VN) nhiều ngày để nạp vào bronze.

Xuất ra (trong CONFIG.data_dir):
  agents.csv                  — danh sách môi giới (dimension nhỏ)
  listings_YYYY-MM-DD.json    — tin đăng theo từng "ngày crawl" (nhiều file)
  price_history.csv           — lịch sử thay đổi giá theo listing_id

Có chèn CHỦ Ý vài bản ghi "bẩn" để silver xử lý:
  * trùng listing_id (cùng tin xuất hiện ở 2 ngày -> upsert/dedupe)
  * giá âm / bằng 0, diện tích = 0
  * tên quận sai chính tả / khác hoa-thường ("quan 1", "Q.1", "Quận  1")
  * trạng thái lẫn lộn ("con", "Còn", "available")
"""

from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

from loguru import logger

from lakehouse.config import CONFIG

# --- bảng từ vựng VN ---
PROPERTY_TYPES = ["can_ho", "nha_pho", "dat_nen"]
PROPERTY_TYPES_VN = {"can_ho": "Căn hộ", "nha_pho": "Nhà phố", "dat_nen": "Đất nền"}

# tỉnh/thành -> các quận chuẩn
PROVINCES = {
    "Hồ Chí Minh": ["Quận 1", "Quận 3", "Quận 7", "Bình Thạnh", "Thủ Đức", "Gò Vấp"],
    "Hà Nội": ["Ba Đình", "Cầu Giấy", "Đống Đa", "Hai Bà Trưng", "Hoàng Mai"],
    "Đà Nẵng": ["Hải Châu", "Sơn Trà", "Ngũ Hành Sơn"],
}

# biến thể "bẩn" của tên quận -> dạng chuẩn (silver sẽ chuẩn hoá lại)
DIRTY_DISTRICT_VARIANTS = {
    "Quận 1": ["quan 1", "Q.1", "Quận  1", "QUAN 1"],
    "Bình Thạnh": ["binh thanh", "Q.Bình Thạnh"],
    "Cầu Giấy": ["cau giay", "Cầu giấy"],
}

STREETS = [
    "Nguyễn Huệ",
    "Lê Lợi",
    "Trần Hưng Đạo",
    "Phạm Văn Đồng",
    "Võ Văn Kiệt",
    "Lý Thường Kiệt",
]


def _seed_agents() -> list[dict]:
    names = [
        "Nguyễn Văn An",
        "Trần Thị Bình",
        "Lê Hoàng Cường",
        "Phạm Thu Dung",
        "Vũ Minh Đức",
        "Đặng Thị Hoa",
        "Bùi Quốc Khánh",
        "Hồ Thị Lan",
    ]
    return [
        {
            "agent_id": f"AG{idx:03d}",
            "agent_name": name,
            "phone": f"09{random.randint(10000000, 99999999)}",
            "agency": random.choice(["NhàTốt Pro", "An Cư Land", "Phú Mỹ Hưng RE", "Đất Việt"]),
        }
        for idx, name in enumerate(names, start=1)
    ]


def _price_for(ptype: str, area: float) -> int:
    """Giá VND ~ theo loại BĐS và diện tích (đơn vị: đồng)."""
    per_m2 = {
        "can_ho": random.randint(45_000_000, 90_000_000),
        "nha_pho": random.randint(80_000_000, 200_000_000),
        "dat_nen": random.randint(30_000_000, 120_000_000),
    }[ptype]
    return int(per_m2 * area)


def _maybe_dirty_district(clean: str) -> str:
    if clean in DIRTY_DISTRICT_VARIANTS and random.random() < 0.25:
        return random.choice(DIRTY_DISTRICT_VARIANTS[clean])
    return clean


def generate(
    *,
    n_days: int = 3,
    listings_per_day: int = 60,
    seed: int = 42,
    out_dir: Path | None = None,
) -> dict[str, Path]:
    """Sinh toàn bộ bộ dữ liệu. Trả về dict các path đã ghi."""
    random.seed(seed)
    out_dir = out_dir or CONFIG.data_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    agents = _seed_agents()
    agent_ids = [a["agent_id"] for a in agents]

    # agents.csv
    agents_path = out_dir / "agents.csv"
    with agents_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(agents[0].keys()))
        w.writeheader()
        w.writerows(agents)

    written: dict[str, Path] = {"agents": agents_path}
    price_history: list[dict] = []
    base_day = date(2026, 5, 1)
    listing_counter = 0
    # giữ lại vài listing_id để tái xuất hiện ngày sau (mô phỏng cập nhật giá/trạng thái)
    carry_over: list[dict] = []

    for d in range(n_days):
        day = base_day + timedelta(days=d)
        rows: list[dict] = []

        # 1) tái xuất hiện một số tin cũ với GIÁ MỚI (tạo trùng listing_id giữa các ngày)
        for old in carry_over:
            new_price = int(old["price_vnd"] * random.uniform(0.9, 1.12))
            sold = random.random() < 0.3
            rows.append(
                {
                    **old,
                    "price_vnd": new_price,
                    "status": random.choice(["Còn", "con", "available"]) if not sold else "Đã bán",
                    "crawl_date": day.isoformat(),
                }
            )
            price_history.append(
                {
                    "listing_id": old["listing_id"],
                    "change_date": day.isoformat(),
                    "old_price_vnd": old["price_vnd"],
                    "new_price_vnd": new_price,
                }
            )

        # 2) tin mới trong ngày
        n_new = listings_per_day - len(carry_over)
        for _ in range(n_new):
            listing_counter += 1
            lid = f"L{listing_counter:06d}"
            province = random.choice(list(PROVINCES.keys()))
            district_clean = random.choice(PROVINCES[province])
            ptype = random.choice(PROPERTY_TYPES)
            area = round(random.uniform(28, 220), 1)
            price = _price_for(ptype, area)

            # chèn record bẩn ~6%: giá/diện tích lỗi
            if random.random() < 0.06:
                price = random.choice([0, -price, price])
                area = random.choice([0.0, area])

            row = {
                "listing_id": lid,
                "title": f"{PROPERTY_TYPES_VN[ptype]} {random.choice(STREETS)}, {district_clean}",
                "property_type": ptype,
                "province": province,
                "district": _maybe_dirty_district(district_clean),
                "area_m2": area,
                "price_vnd": price,
                "bedrooms": random.choice([0, 1, 2, 3, 4]) if ptype != "dat_nen" else 0,
                "status": random.choice(["Còn", "con", "available", "Đã bán"]),
                "agent_id": random.choice(agent_ids),
                "crawl_date": day.isoformat(),
            }
            rows.append(row)
            # lưu lại "phiên bản sạch" để carry-over (dùng district chuẩn)
            row_clean = {
                **row,
                "district": district_clean,
                "price_vnd": price if price > 0 else _price_for(ptype, max(area, 30)),
            }
            if random.random() < 0.2:
                carry_over.append(row_clean)

        # giới hạn carry-over để khỏi phình
        carry_over = carry_over[-15:]

        path = out_dir / f"listings_{day.isoformat()}.json"
        with path.open("w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
        written[f"listings_{day.isoformat()}"] = path
        logger.info("Đã sinh {} tin cho ngày {}", len(rows), day.isoformat())

    # price_history.csv
    ph_path = out_dir / "price_history.csv"
    with ph_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["listing_id", "change_date", "old_price_vnd", "new_price_vnd"]
        )
        w.writeheader()
        w.writerows(price_history)
    written["price_history"] = ph_path
    logger.info("Đã sinh {} bản ghi price_history", len(price_history))

    return written


if __name__ == "__main__":
    CONFIG.ensure_dirs()
    paths = generate()
    logger.success("Hoàn tất sinh dữ liệu vào {}", CONFIG.data_dir)
    for k, p in paths.items():
        logger.info("  {} -> {}", k, p)
