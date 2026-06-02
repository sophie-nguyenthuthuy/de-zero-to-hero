"""Test parse Debezium envelope -> TripEvent (deterministic, không cần Kafka)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cdc.models import (
    DebeziumParseError,
    Op,
    TripStatus,
    parse_envelope,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parse_create_event():
    ev = parse_envelope(_load("trip_create.json"))
    assert ev.op == Op.CREATE
    assert ev.before is None
    assert ev.after is not None
    assert ev.trip_id == 1001
    assert ev.after.status == TripStatus.CREATED
    assert ev.after.fare_vnd == 55000
    assert ev.after.distance_km == 8.5
    assert ev.source_table == "trips"
    assert ev.ts_ms == 1717300000000


def test_parse_update_to_completed():
    ev = parse_envelope(_load("trip_complete.json"))
    assert ev.op == Op.UPDATE
    assert ev.before.status == TripStatus.ONGOING
    assert ev.after.status == TripStatus.COMPLETED
    assert ev.after.pickup_quan == "Quận 1"


def test_parse_delete_event_is_tombstone():
    ev = parse_envelope(_load("trip_delete.json"))
    assert ev.op == Op.DELETE
    assert ev.after is None
    assert ev.before is not None
    assert ev.trip_id == 1001
    assert ev.is_tombstone is True


def test_parse_unwrapped_flat_message():
    ev = parse_envelope(_load("trip_unwrapped.json"))
    assert ev.op == Op.UPDATE
    assert ev.after is not None
    assert ev.after.trip_id == 4004
    assert ev.after.status == TripStatus.COMPLETED
    assert ev.ts_ms == 1717301200000


def test_envelope_without_payload_wrapper():
    # Một số converter gửi payload phẳng không bọc "schema"/"payload".
    inner = _load("trip_create.json")["payload"]
    ev = parse_envelope(inner)
    assert ev.op == Op.CREATE
    assert ev.trip_id == 1001


def test_parse_missing_op_raises():
    with pytest.raises(DebeziumParseError):
        parse_envelope({"payload": {"before": None, "after": None}})


def test_parse_invalid_op_raises():
    with pytest.raises(DebeziumParseError):
        parse_envelope({"payload": {"op": "zzz", "after": {"trip_id": 1, "status": "CREATED"}}})


def test_parse_create_without_after_raises():
    with pytest.raises(DebeziumParseError):
        parse_envelope({"payload": {"op": "c", "after": None}})


def test_parse_non_dict_raises():
    with pytest.raises(DebeziumParseError):
        parse_envelope(["not", "a", "dict"])  # type: ignore[arg-type]


def test_invalid_status_in_row_raises():
    bad = {
        "payload": {
            "op": "c",
            "after": {"trip_id": 9, "status": "FLYING"},
        }
    }
    with pytest.raises(DebeziumParseError):
        parse_envelope(bad)


def test_ts_property_returns_datetime():
    ev = parse_envelope(_load("trip_create.json"))
    assert ev.ts.year == 2024
