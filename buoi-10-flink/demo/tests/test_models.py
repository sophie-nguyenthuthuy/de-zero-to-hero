"""Test mô hình pydantic: chuẩn hoá event_time, key, validate."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from src.streaming.models import Alert, AlertKind, Metric, SensorReading


def test_event_time_from_epoch_ms():
    r = SensorReading(
        device_id="d",
        farm="Đà Lạt",
        metric=Metric.NHIET_DO,
        value=36.0,
        event_time_ms=1_700_000_000_000,
    )
    assert r.event_time_ms == 1_700_000_000_000


def test_event_time_from_seconds_coerced_to_ms():
    # số trông giống epoch-seconds -> tự nhân 1000
    r = SensorReading(
        device_id="d",
        farm="Đà Lạt",
        metric=Metric.NHIET_DO,
        value=36.0,
        event_time_ms=1_700_000_000,
    )
    assert r.event_time_ms == 1_700_000_000_000


def test_event_time_from_iso_string():
    r = SensorReading(
        device_id="d",
        farm="Đà Lạt",
        metric=Metric.PH,
        value=6.5,
        event_time_ms="2026-06-01T06:00:00Z",
    )
    expected = int(datetime(2026, 6, 1, 6, 0, tzinfo=timezone.utc).timestamp() * 1000)
    assert r.event_time_ms == expected


def test_event_time_from_datetime():
    dt = datetime(2026, 6, 1, 6, 0, tzinfo=timezone.utc)
    r = SensorReading(device_id="d", farm="f", metric=Metric.PH, value=6.5, event_time_ms=dt)
    assert r.event_time == dt


def test_key_is_farm_metric():
    r = SensorReading(
        device_id="d", farm="Lâm Đồng", metric=Metric.DO_AM_DAT, value=20.0, event_time_ms=0
    )
    assert r.key() == ("Lâm Đồng", "do_am_dat")


def test_invalid_metric_rejected():
    with pytest.raises(ValidationError):
        SensorReading(device_id="d", farm="f", metric="khong_ton_tai", value=1.0, event_time_ms=0)


def test_roundtrip_json():
    r = SensorReading(
        device_id="d", farm="Đà Lạt", metric=Metric.NHIET_DO, value=36.5, event_time_ms=1000
    )
    again = SensorReading.model_validate_json(r.model_dump_json())
    assert again == r


def test_alert_str_renders():
    a = Alert(
        kind=AlertKind.LOW_THRESHOLD,
        farm="Đà Lạt",
        metric=Metric.DO_AM_DAT,
        window_start_ms=0,
        window_end_ms=60_000,
        observed=25.0,
        threshold=30.0,
        message="Cần tưới.",
    )
    s = str(a)
    assert "low_threshold" in s
    assert "Đà Lạt" in s
