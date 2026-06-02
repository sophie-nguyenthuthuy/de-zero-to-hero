"""Test DQ gate batch + stream."""

from __future__ import annotations

from datetime import datetime

import duckdb

from dulichviet.quality import checks
from dulichviet.streaming.events import BookingEvent, ClickEvent


def test_batch_gate_passes_on_good_warehouse(built_warehouse):
    config, _ = built_warehouse
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        gate = checks.run_batch_gate(con)
    finally:
        con.close()
    assert gate.passed
    names = {c.name for c in gate.checks}
    assert {
        "min_bookings",
        "no_null_keys",
        "min_revenue",
        "no_dirty_rows",
        "gold_matches_silver",
    } <= names


def test_silver_only_gate_passes(built_warehouse):
    config, _ = built_warehouse
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        gate = checks.run_batch_gate_silver_only(con)
    finally:
        con.close()
    assert gate.passed


def test_batch_gate_fails_when_dirty_injected(built_warehouse):
    config, _ = built_warehouse
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        # tiêm 1 bản ghi bẩn vào silver -> no_dirty_rows phải fail
        con.execute(
            "INSERT INTO silver.bookings SELECT * REPLACE (-1 AS amount_vnd) "
            "FROM silver.bookings LIMIT 1"
        )
        gate = checks.run_batch_gate(con)
    finally:
        con.close()
    assert not gate.passed
    assert any(c.name == "no_dirty_rows" and not c.passed for c in gate.checks)


def test_stream_gate_pass_and_fail():
    base = datetime(2026, 6, 1, 9, 0, 0)
    good = [
        BookingEvent(
            event_id="b1",
            destination_id="HLG",
            channel="web",
            ts=base,
            amount_vnd=1_000_000,
            rooms=1,
        ),
        ClickEvent(event_id="c1", destination_id="DLT", channel="ios", ts=base, page="home"),
    ]
    assert checks.run_stream_gate(good).passed

    # không có booking -> has_bookings fail
    only_click = [
        ClickEvent(event_id="c", destination_id="HLG", channel="web", ts=base, page="home")
    ]
    res = checks.run_stream_gate(only_click)
    assert not res.passed
    assert any(c.name == "has_bookings" and not c.passed for c in res.checks)

    # destination lạ -> known_destinations fail
    bad_dest = [
        BookingEvent(
            event_id="b", destination_id="ZZZ", channel="web", ts=base, amount_vnd=1, rooms=1
        )
    ]
    res2 = checks.run_stream_gate(bad_dest)
    assert not res2.passed
    assert any(c.name == "known_destinations" and not c.passed for c in res2.checks)
