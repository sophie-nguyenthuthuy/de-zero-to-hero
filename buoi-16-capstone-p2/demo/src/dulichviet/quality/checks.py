"""Cổng chất lượng dữ liệu (DQ gate) cho batch & stream.

Mỗi check trả về CheckResult(name, passed, detail). run_batch_gate / run_stream_gate
gom nhiều check; gate "pass" khi MỌI check pass. Orchestrator dùng kết quả để halt.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import duckdb

from dulichviet import config
from dulichviet.streaming.events import BaseEvent, BookingEvent


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class GateResult:
    passed: bool
    checks: list[CheckResult]

    def failures(self) -> list[CheckResult]:
        return [c for c in self.checks if not c.passed]

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail} for c in self.checks
            ],
        }


def _gate(checks: list[CheckResult]) -> GateResult:
    return GateResult(passed=all(c.passed for c in checks), checks=checks)


def run_batch_gate(con: duckdb.DuckDBPyConnection | None = None) -> GateResult:
    """Kiểm tra silver/gold sau batch.

    - đủ số booking hợp lệ tối thiểu.
    - không null ở cột khoá.
    - doanh thu dương & vượt ngưỡng tối thiểu.
    - không còn amount<=0 lọt vào silver.
    """
    own = con is None
    if con is None:
        con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        checks: list[CheckResult] = []

        n = con.execute("SELECT COUNT(*) FROM silver.bookings").fetchone()[0]
        checks.append(
            CheckResult(
                "min_bookings",
                n >= config.DQ_MIN_BOOKINGS,
                f"{n} booking hợp lệ (cần >= {config.DQ_MIN_BOOKINGS})",
            )
        )

        nulls = con.execute(
            """
            SELECT COUNT(*) FROM silver.bookings
            WHERE booking_id IS NULL OR destination_id IS NULL OR amount_vnd IS NULL
            """
        ).fetchone()[0]
        checks.append(CheckResult("no_null_keys", nulls == 0, f"{nulls} null ở cột khoá"))

        rev = con.execute("SELECT COALESCE(SUM(amount_vnd),0) FROM silver.bookings").fetchone()[0]
        checks.append(
            CheckResult(
                "min_revenue",
                rev >= config.DQ_MIN_REVENUE_VND,
                f"doanh thu {rev:,} VND (cần >= {config.DQ_MIN_REVENUE_VND:,})",
            )
        )

        bad = con.execute(
            "SELECT COUNT(*) FROM silver.bookings WHERE amount_vnd <= 0 OR nights <= 0"
        ).fetchone()[0]
        checks.append(CheckResult("no_dirty_rows", bad == 0, f"{bad} bản ghi bẩn lọt silver"))

        # gold nhất quán với silver về tổng doanh thu
        g = con.execute(
            "SELECT COALESCE(SUM(revenue_vnd),0) FROM gold.mart_destination"
        ).fetchone()[0]
        checks.append(
            CheckResult(
                "gold_matches_silver",
                int(g) == int(rev),
                f"gold={g:,} vs silver={rev:,}",
            )
        )

        return _gate(checks)
    finally:
        if own:
            con.close()


def run_batch_gate_silver_only(con: duckdb.DuckDBPyConnection | None = None) -> GateResult:
    """DQ gate chạy NGAY sau silver (chưa có gold): chỉ kiểm silver.

    Tách khỏi run_batch_gate (vốn còn check gold) để đặt gate đúng vị trí trong DAG.
    """
    own = con is None
    if con is None:
        con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        checks: list[CheckResult] = []
        n = con.execute("SELECT COUNT(*) FROM silver.bookings").fetchone()[0]
        checks.append(
            CheckResult(
                "min_bookings",
                n >= config.DQ_MIN_BOOKINGS,
                f"{n} booking hợp lệ (cần >= {config.DQ_MIN_BOOKINGS})",
            )
        )
        nulls = con.execute(
            """
            SELECT COUNT(*) FROM silver.bookings
            WHERE booking_id IS NULL OR destination_id IS NULL OR amount_vnd IS NULL
            """
        ).fetchone()[0]
        checks.append(CheckResult("no_null_keys", nulls == 0, f"{nulls} null ở cột khoá"))
        bad = con.execute(
            "SELECT COUNT(*) FROM silver.bookings WHERE amount_vnd <= 0 OR nights <= 0"
        ).fetchone()[0]
        checks.append(CheckResult("no_dirty_rows", bad == 0, f"{bad} bản ghi bẩn lọt silver"))
        return _gate(checks)
    finally:
        if own:
            con.close()


def run_stream_gate(events: Iterable[BaseEvent]) -> GateResult:
    """Sanity cho dòng event streaming trước khi tin KPI.

    - có ít nhất 1 booking.
    - mọi amount booking > 0.
    - mọi destination_id thuộc danh mục đã biết.
    """
    events = list(events)
    known = {d["destination_id"] for d in config.DESTINATIONS}
    bookings = [e for e in events if isinstance(e, BookingEvent)]

    checks = [
        CheckResult("has_events", len(events) > 0, f"{len(events)} event"),
        CheckResult("has_bookings", len(bookings) > 0, f"{len(bookings)} booking"),
        CheckResult(
            "positive_amounts",
            all(b.amount_vnd > 0 for b in bookings),
            "tất cả amount > 0",
        ),
        CheckResult(
            "known_destinations",
            all(e.destination_id in known for e in events),
            "destination_id đều hợp lệ",
        ),
    ]
    return _gate(checks)
