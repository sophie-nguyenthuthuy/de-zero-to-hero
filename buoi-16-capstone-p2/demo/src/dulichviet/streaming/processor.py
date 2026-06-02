"""Aggregator cửa sổ THUẦN (pure) — trái tim của lớp streaming, dễ test.

Tumbling window theo event-time (mặc định 60s). Với mỗi cửa sổ tính:
  - bookings_per_minute : số booking / phút (chuẩn hoá theo độ dài cửa sổ).
  - live_revenue_vnd    : tổng doanh thu booking trong cửa sổ.
  - top_destinations    : top điểm đến theo lượt (booking + click).

Hàm KHÔNG có side-effect (không I/O) -> test giá trị CHÍNH XÁC.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from dulichviet import config
from dulichviet.streaming.events import BaseEvent, BookingEvent


def window_start(ts: datetime, window_seconds: int) -> datetime:
    """Mốc đầu cửa sổ tumbling chứa ts (cắt theo bội số window_seconds trong ngày)."""
    epoch = ts.timestamp()
    bucket = int(epoch // window_seconds) * window_seconds
    return datetime.fromtimestamp(bucket, tz=ts.tzinfo)


@dataclass
class WindowKPI:
    window_start: datetime
    window_seconds: int
    bookings: int = 0
    clicks: int = 0
    live_revenue_vnd: int = 0
    _dest_counts: Counter = field(default_factory=Counter)

    @property
    def bookings_per_minute(self) -> float:
        """Số booking quy về mỗi phút."""
        return round(self.bookings * 60.0 / self.window_seconds, 4)

    def top_destinations(self, k: int = 3) -> list[dict]:
        """Top-k điểm đến theo tổng lượt; tie-break theo destination_id để ổn định."""
        items = sorted(self._dest_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        return [{"destination_id": d, "hits": c} for d, c in items[:k]]

    def to_dict(self, top_k: int = 3) -> dict:
        return {
            "window_start": self.window_start.isoformat(),
            "window_seconds": self.window_seconds,
            "bookings": self.bookings,
            "clicks": self.clicks,
            "bookings_per_minute": self.bookings_per_minute,
            "live_revenue_vnd": self.live_revenue_vnd,
            "top_destinations": self.top_destinations(top_k),
        }


def aggregate_windows(
    events: Iterable[BaseEvent], window_seconds: int = config.WINDOW_SECONDS
) -> list[WindowKPI]:
    """Gom event vào các tumbling window, trả về list KPI theo thứ tự thời gian."""
    buckets: dict[datetime, WindowKPI] = {}
    for ev in events:
        ws = window_start(ev.ts, window_seconds)
        kpi = buckets.get(ws)
        if kpi is None:
            kpi = WindowKPI(window_start=ws, window_seconds=window_seconds)
            buckets[ws] = kpi
        kpi._dest_counts[ev.destination_id] += 1
        if isinstance(ev, BookingEvent):
            kpi.bookings += 1
            kpi.live_revenue_vnd += ev.amount_vnd
        else:
            kpi.clicks += 1
    return [buckets[k] for k in sorted(buckets)]


def overall_snapshot(
    events: Iterable[BaseEvent], window_seconds: int = config.WINDOW_SECONDS
) -> dict:
    """Snapshot tổng toàn dòng (cộng tất cả cửa sổ) cho serving/demo."""
    windows = aggregate_windows(events, window_seconds)
    total_bookings = sum(w.bookings for w in windows)
    total_clicks = sum(w.clicks for w in windows)
    total_revenue = sum(w.live_revenue_vnd for w in windows)

    dest_total: Counter = Counter()
    for w in windows:
        dest_total.update(w._dest_counts)
    top = [
        {"destination_id": d, "hits": c}
        for d, c in sorted(dest_total.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    ]

    n_windows = len(windows) or 1
    return {
        "windows": n_windows,
        "total_bookings": total_bookings,
        "total_clicks": total_clicks,
        "total_revenue_vnd": total_revenue,
        "avg_bookings_per_minute": round(
            sum(w.bookings_per_minute for w in windows) / n_windows, 4
        ),
        "top_destinations": top,
        "per_window": [w.to_dict() for w in windows],
    }


def revenue_by_destination(events: Iterable[BaseEvent]) -> dict[str, int]:
    """Doanh thu live cộng dồn theo điểm đến (chỉ booking)."""
    out: dict[str, int] = defaultdict(int)
    for ev in events:
        if isinstance(ev, BookingEvent):
            out[ev.destination_id] += ev.amount_vnd
    return dict(out)
