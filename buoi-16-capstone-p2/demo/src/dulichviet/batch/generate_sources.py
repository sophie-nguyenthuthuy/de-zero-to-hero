"""Sinh dữ liệu nguồn (deterministic theo SEED) cho lớp batch.

Xuất ra data/raw/:
  - destinations.csv : danh mục điểm đến
  - hotels.csv       : khách sạn theo điểm đến
  - bookings.csv     : đơn đặt phòng (có vài bản ghi "bẩn" để DQ bắt)
  - payments.csv     : thanh toán gắn với booking

Tính deterministic giúp test KPI có giá trị CHÍNH XÁC.
"""

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta

from loguru import logger

from dulichviet import config


def _hotels() -> list[dict]:
    hotels = []
    hid = 1000
    for dest in config.DESTINATIONS:
        for i in range(1, 4):  # 3 khách sạn / điểm đến
            hid += 1
            hotels.append(
                {
                    "hotel_id": hid,
                    "destination_id": dest["destination_id"],
                    "hotel_name": f"KS {dest['name']} {i}",
                    "star": (i % 3) + 3,  # 3..5 sao
                }
            )
    return hotels


def generate(n_bookings: int = 600, seed: int = config.SEED) -> dict[str, int]:
    """Sinh nguồn và ghi CSV. Trả về số bản ghi mỗi bảng."""
    config.ensure_dirs()
    rng = random.Random(seed)

    destinations = config.DESTINATIONS
    hotels = _hotels()

    # destinations.csv
    with open(config.RAW_DIR / "destinations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["destination_id", "name", "region"])
        w.writeheader()
        w.writerows(destinations)

    # hotels.csv
    with open(config.RAW_DIR / "hotels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["hotel_id", "destination_id", "hotel_name", "star"])
        w.writeheader()
        w.writerows(hotels)

    base_day = datetime(2026, 5, 1)
    bookings: list[dict] = []
    payments: list[dict] = []

    for i in range(1, n_bookings + 1):
        hotel = rng.choice(hotels)
        created = base_day + timedelta(
            days=rng.randint(0, 13), hours=rng.randint(0, 23), minutes=rng.randint(0, 59)
        )
        nights = rng.randint(1, 7)
        rooms = rng.randint(1, 3)
        price_per_night = rng.choice([850_000, 1_200_000, 1_800_000, 2_500_000, 3_400_000])
        amount = price_per_night * nights * rooms
        status = rng.choices(["confirmed", "cancelled"], weights=[0.85, 0.15])[0]

        booking = {
            "booking_id": i,
            "hotel_id": hotel["hotel_id"],
            "destination_id": hotel["destination_id"],
            "channel": rng.choice(config.CHANNELS),
            "created_at": created.isoformat(timespec="seconds"),
            "nights": nights,
            "rooms": rooms,
            "amount_vnd": amount,
            "status": status,
        }

        # Tiêm vài bản ghi BẨN (để DQ + silver lọc): amount âm, nights = 0.
        if i % 97 == 0:
            booking["amount_vnd"] = -abs(amount)
        if i % 89 == 0:
            booking["nights"] = 0

        bookings.append(booking)

        # payment chỉ cho đơn confirmed & sạch
        if status == "confirmed" and booking["amount_vnd"] > 0 and booking["nights"] > 0:
            payments.append(
                {
                    "payment_id": 50_000 + i,
                    "booking_id": i,
                    "method": rng.choice(config.PAYMENT_METHODS),
                    "amount_vnd": booking["amount_vnd"],
                    "paid_at": (created + timedelta(minutes=rng.randint(1, 120))).isoformat(
                        timespec="seconds"
                    ),
                }
            )

    with open(config.RAW_DIR / "bookings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "booking_id",
                "hotel_id",
                "destination_id",
                "channel",
                "created_at",
                "nights",
                "rooms",
                "amount_vnd",
                "status",
            ],
        )
        w.writeheader()
        w.writerows(bookings)

    with open(config.RAW_DIR / "payments.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["payment_id", "booking_id", "method", "amount_vnd", "paid_at"]
        )
        w.writeheader()
        w.writerows(payments)

    counts = {
        "destinations": len(destinations),
        "hotels": len(hotels),
        "bookings": len(bookings),
        "payments": len(payments),
    }
    logger.info("Đã sinh nguồn: {}", counts)
    return counts


if __name__ == "__main__":
    generate()
