"""Test aggregator streaming — giá trị CHÍNH XÁC, không phụ thuộc I/O."""

from __future__ import annotations

from datetime import datetime

from dulichviet.streaming.events import BookingEvent, ClickEvent
from dulichviet.streaming.processor import (
    aggregate_windows,
    overall_snapshot,
    revenue_by_destination,
    window_start,
)


def _evts():
    base = datetime(2026, 6, 1, 9, 0, 0)
    return [
        # cửa sổ 09:00:00 (60s)
        BookingEvent(
            event_id="b1",
            destination_id="HLG",
            channel="web",
            ts=base,
            amount_vnd=1_000_000,
            rooms=1,
        ),
        ClickEvent(
            event_id="c1",
            destination_id="HLG",
            channel="web",
            ts=base.replace(second=10),
            page="home",
        ),
        BookingEvent(
            event_id="b2",
            destination_id="DLT",
            channel="ios",
            ts=base.replace(second=30),
            amount_vnd=2_000_000,
            rooms=2,
        ),
        # cửa sổ 09:01:00
        BookingEvent(
            event_id="b3",
            destination_id="HLG",
            channel="web",
            ts=base.replace(minute=1, second=5),
            amount_vnd=500_000,
            rooms=1,
        ),
    ]


def test_window_start_buckets_to_minute():
    ws = window_start(datetime(2026, 6, 1, 9, 0, 47), 60)
    assert ws == datetime(2026, 6, 1, 9, 0, 0)


def test_aggregate_two_windows_exact():
    wins = aggregate_windows(_evts(), window_seconds=60)
    assert len(wins) == 2

    w0, w1 = wins
    # cửa sổ 1: 2 booking + 1 click, doanh thu 3,000,000
    assert w0.bookings == 2
    assert w0.clicks == 1
    assert w0.live_revenue_vnd == 3_000_000
    assert w0.bookings_per_minute == 2.0
    # HLG có 2 hit (1 booking + 1 click), DLT 1 hit -> top HLG
    assert w0.top_destinations(1) == [{"destination_id": "HLG", "hits": 2}]

    # cửa sổ 2: 1 booking
    assert w1.bookings == 1
    assert w1.live_revenue_vnd == 500_000
    assert w1.bookings_per_minute == 1.0


def test_overall_snapshot_exact():
    snap = overall_snapshot(_evts(), window_seconds=60)
    assert snap["windows"] == 2
    assert snap["total_bookings"] == 3
    assert snap["total_clicks"] == 1
    assert snap["total_revenue_vnd"] == 3_500_000
    # HLG: 3 hit (2 booking + 1 click), DLT: 1 hit
    assert snap["top_destinations"][0] == {"destination_id": "HLG", "hits": 3}
    # avg bookings/min = (2.0 + 1.0)/2
    assert snap["avg_bookings_per_minute"] == 1.5


def test_revenue_by_destination_exact():
    rev = revenue_by_destination(_evts())
    assert rev == {"HLG": 1_500_000, "DLT": 2_000_000}


def test_top_destination_tiebreak_stable():
    base = datetime(2026, 6, 1, 9, 0, 0)
    evts = [
        ClickEvent(event_id="c1", destination_id="PQC", channel="web", ts=base, page="home"),
        ClickEvent(event_id="c2", destination_id="HLG", channel="web", ts=base, page="home"),
    ]
    snap = overall_snapshot(evts, 60)
    # cùng 1 hit -> tie-break theo destination_id tăng dần: HLG trước PQC
    assert [t["destination_id"] for t in snap["top_destinations"]] == ["HLG", "PQC"]
