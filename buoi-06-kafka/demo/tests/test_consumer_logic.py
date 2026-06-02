"""Test logic materialize của consumer — thuần, không cần Kafka.

Khẳng định con số doanh thu cụ thể theo quận và chuyển trạng thái.
"""

from __future__ import annotations

import json
from pathlib import Path

from cdc.consumer import TripMaterializer, parse_messages
from cdc.models import Op, TripEvent, TripRow, TripStatus
from cdc.producer import count_ops, simulate_batch, simulate_lifecycle

FIXTURES = Path(__file__).parent / "fixtures"


def _ev(op: Op, trip_id: int, status: TripStatus, quan: str, fare: int) -> TripEvent:
    row = TripRow(trip_id=trip_id, status=status, pickup_quan=quan, fare_vnd=fare)
    if op == Op.DELETE:
        return TripEvent(op=op, before=row, after=None)
    return TripEvent(op=op, after=row)


def test_single_trip_lifecycle_revenue():
    events = [
        _ev(Op.CREATE, 1, TripStatus.CREATED, "Quận 1", 55000),
        _ev(Op.UPDATE, 1, TripStatus.ACCEPTED, "Quận 1", 55000),
        _ev(Op.UPDATE, 1, TripStatus.ONGOING, "Quận 1", 55000),
        _ev(Op.UPDATE, 1, TripStatus.COMPLETED, "Quận 1", 55000),
    ]
    view = TripMaterializer().apply_all(events)
    assert view.trips[1].status == TripStatus.COMPLETED
    assert view.revenue_by_quan["Quận 1"] == 55000
    assert view.completed_count == 1
    assert view.cancelled_count == 0


def test_revenue_counted_only_once_on_duplicate_completed():
    # At-least-once: cùng 1 event COMPLETED tới 2 lần -> KHÔNG cộng đôi.
    events = [
        _ev(Op.CREATE, 1, TripStatus.CREATED, "Quận 1", 55000),
        _ev(Op.UPDATE, 1, TripStatus.COMPLETED, "Quận 1", 55000),
        _ev(Op.UPDATE, 1, TripStatus.COMPLETED, "Quận 1", 55000),
    ]
    view = TripMaterializer().apply_all(events)
    assert view.revenue_by_quan["Quận 1"] == 55000
    assert view.completed_count == 1


def test_revenue_aggregated_per_quan():
    events = [
        _ev(Op.UPDATE, 1, TripStatus.COMPLETED, "Quận 1", 50000),
        _ev(Op.UPDATE, 2, TripStatus.COMPLETED, "Quận 1", 30000),
        _ev(Op.UPDATE, 3, TripStatus.COMPLETED, "Quận 3", 70000),
    ]
    view = TripMaterializer().apply_all(events)
    assert view.revenue_by_quan["Quận 1"] == 80000
    assert view.revenue_by_quan["Quận 3"] == 70000
    assert view.completed_count == 3


def test_cancelled_trip_no_revenue():
    events = [
        _ev(Op.CREATE, 9, TripStatus.CREATED, "Quận 3", 32000),
        _ev(Op.UPDATE, 9, TripStatus.CANCELLED, "Quận 3", 32000),
    ]
    view = TripMaterializer().apply_all(events)
    assert "Quận 3" not in view.revenue_by_quan
    assert view.cancelled_count == 1
    assert view.completed_count == 0


def test_delete_marks_trip_removed_from_summary():
    events = [
        _ev(Op.CREATE, 5, TripStatus.CREATED, "Quận 5", 40000),
        _ev(Op.UPDATE, 5, TripStatus.COMPLETED, "Quận 5", 40000),
        _ev(Op.DELETE, 5, TripStatus.COMPLETED, "Quận 5", 40000),
    ]
    view = TripMaterializer().apply_all(events)
    # Doanh thu đã ghi nhận vẫn giữ; nhưng trip biến mất khỏi summary hiển thị.
    assert view.revenue_by_quan["Quận 5"] == 40000
    assert "trip_summary" in view.as_dict()
    assert 5 not in view.as_dict()["trip_summary"]


def test_parse_messages_from_fixtures_and_dlq():
    raws = [
        (FIXTURES / "trip_create.json").read_text(encoding="utf-8"),
        (FIXTURES / "trip_complete.json").read_text(encoding="utf-8"),
        (FIXTURES / "trip_complete_q3.json").read_text(encoding="utf-8"),
        (FIXTURES / "trip_cancel_q3.json").read_text(encoding="utf-8"),
        "{ này không phải JSON",  # -> dead letter
        json.dumps({"payload": {"op": "zzz"}}),  # op sai -> dead letter
    ]
    view, dlq = parse_messages(raws)
    # trip 1001 hoàn thành ở Quận 1 (55000); trip 3003 hoàn thành ở Quận 3 (70000).
    assert view.revenue_by_quan["Quận 1"] == 55000
    assert view.revenue_by_quan["Quận 3"] == 70000
    assert view.completed_count == 2
    assert view.cancelled_count == 1
    assert len(dlq) == 2


def test_producer_simulate_lifecycle_is_deterministic():
    ops_a = simulate_lifecycle(7, 1, 2)
    ops_b = simulate_lifecycle(7, 1, 2)
    assert [o.params for o in ops_a] == [o.params for o in ops_b]
    # Happy path = 1 INSERT + 3 UPDATE.
    assert count_ops(ops_a) == {"INSERT": 1, "UPDATE": 3}


def test_producer_cancel_path_shape():
    ops = simulate_lifecycle(8, 1, 2, cancel=True)
    assert count_ops(ops) == {"INSERT": 1, "UPDATE": 1}
    assert ops[-1].params[0] == "CANCELLED"


def test_producer_batch_counts():
    ops = simulate_batch(10, seed=1)
    counts = count_ops(ops)
    assert counts["INSERT"] == 10
    assert counts["UPDATE"] >= 10
