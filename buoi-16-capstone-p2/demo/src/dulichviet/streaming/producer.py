"""Producer mô phỏng: phát ra dòng event (booking + click) deterministic theo seed.

Không cần Kafka — đây là generator Python thuần, trả về list/iterator các event.
Trong docker-compose (đường nâng cao) producer này sẽ đẩy vào Kafka topic.
"""

from __future__ import annotations

import random
from collections.abc import Iterator
from datetime import datetime, timedelta

from dulichviet import config
from dulichviet.streaming.events import BaseEvent, BookingEvent, ClickEvent


def simulate_events(
    n: int = 300,
    seed: int = config.SEED,
    start: datetime | None = None,
    step_seconds: float = 1.0,
) -> list[BaseEvent]:
    """Sinh n event với event-time tăng dần đều (step_seconds mỗi event).

    Tỉ lệ ~ 1 booking : 3 click. Doanh thu booking lấy từ bậc giá cố định.
    """
    rng = random.Random(seed)
    start = start or datetime(2026, 6, 1, 9, 0, 0)
    dest_ids = [d["destination_id"] for d in config.DESTINATIONS]
    prices = [850_000, 1_200_000, 1_800_000, 2_500_000, 3_400_000]
    pages = ["home", "search", "detail", "checkout"]

    events: list[BaseEvent] = []
    for i in range(n):
        ts = start + timedelta(seconds=step_seconds * i)
        dest = rng.choice(dest_ids)
        channel = rng.choice(config.CHANNELS)
        if i % 4 == 0:  # 1/4 là booking
            events.append(
                BookingEvent(
                    event_id=f"bk-{i:05d}",
                    destination_id=dest,
                    channel=channel,
                    ts=ts,
                    amount_vnd=rng.choice(prices) * rng.randint(1, 3),
                    rooms=rng.randint(1, 3),
                )
            )
        else:
            events.append(
                ClickEvent(
                    event_id=f"ck-{i:05d}",
                    destination_id=dest,
                    channel=channel,
                    ts=ts,
                    page=rng.choice(pages),
                )
            )
    return events


def stream_events(**kwargs) -> Iterator[BaseEvent]:
    """Phiên bản iterator (lazy) của simulate_events."""
    yield from simulate_events(**kwargs)
