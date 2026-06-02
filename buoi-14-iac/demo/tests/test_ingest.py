"""Unit test hàm transform THUẦN của dịch vụ ingest công-tơ.

Chạy: pytest -q  (hoặc: python -m pytest tests/)
Test trên fixture cố định -> kết quả chính xác (exact assertions).
"""

import os
import sys

import pytest

# Cho phép import module app/ khi chạy pytest từ gốc dự án.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from ingest_meters import (  # noqa: E402
    ValidationError,
    normalize_meter_id,
    parse_kwh,
    parse_timestamp,
    read_csv,
    summarize_by_tinh,
    transform_batch,
    transform_reading,
)


# --- Fixture dữ liệu công-tơ cố định ---
GOOD_ROW = {
    "meter_id": " ct-hn-100001 ",
    "customer": "Nguyễn An",
    "tinh": "Hà Nội",
    "kwh": "123.456",
    "timestamp": "2026-06-01T08:30:00Z",
}


def test_normalize_meter_id():
    assert normalize_meter_id(" ct-hn-1 ") == "CT-HN-1"
    with pytest.raises(ValidationError):
        normalize_meter_id("  ")


def test_parse_kwh_rounds_and_rejects_negative():
    assert parse_kwh("123.456") == 123.46
    assert parse_kwh(0) == 0.0
    with pytest.raises(ValidationError):
        parse_kwh("-5")
    with pytest.raises(ValidationError):
        parse_kwh("abc")


def test_parse_timestamp_normalizes_to_utc_iso():
    assert parse_timestamp("2026-06-01T08:30:00Z") == "2026-06-01T08:30:00+00:00"
    # Không có tz -> mặc định UTC.
    assert parse_timestamp("2026-06-01T08:30:00") == "2026-06-01T08:30:00+00:00"
    with pytest.raises(ValidationError):
        parse_timestamp("không-phải-ngày")


def test_transform_reading_exact():
    out = transform_reading(GOOD_ROW)
    assert out == {
        "meter_id": "CT-HN-100001",
        "customer": "Nguyễn An",
        "tinh": "Hà Nội",
        "kwh": 123.46,
        "reading_ts": "2026-06-01T08:30:00+00:00",
    }


def test_transform_reading_invalid_tinh():
    bad = dict(GOOD_ROW, tinh="Singapore")
    with pytest.raises(ValidationError):
        transform_reading(bad)


def test_transform_batch_splits_valid_and_errors():
    rows = [
        GOOD_ROW,
        dict(GOOD_ROW, meter_id="CT-HN-2", kwh="-1"),  # lỗi kwh âm
        dict(GOOD_ROW, meter_id="CT-HN-3", tinh="Mỹ"),  # lỗi tỉnh
        dict(GOOD_ROW, meter_id="CT-HCM-4", tinh="Hồ Chí Minh"),
    ]
    valid, errors = transform_batch(rows)
    assert len(valid) == 2
    assert len(errors) == 2
    assert {e["reason"].split(":")[0] for e in errors}


def test_transform_batch_dedupes_same_key():
    rows = [GOOD_ROW, dict(GOOD_ROW)]  # cùng meter_id + timestamp
    valid, errors = transform_batch(rows)
    assert len(valid) == 1
    assert errors == []


def test_summarize_by_tinh_exact():
    valid, _ = transform_batch(
        [
            dict(GOOD_ROW, meter_id="CT-HN-1", kwh="100", tinh="Hà Nội"),
            dict(
                GOOD_ROW,
                meter_id="CT-HN-2",
                kwh="50.5",
                tinh="Hà Nội",
                timestamp="2026-06-02T08:30:00Z",
            ),
            dict(
                GOOD_ROW,
                meter_id="CT-DN-1",
                kwh="200",
                tinh="Đà Nẵng",
                timestamp="2026-06-03T08:30:00Z",
            ),
        ]
    )
    assert summarize_by_tinh(valid) == {"Hà Nội": 150.5, "Đà Nẵng": 200.0}


def test_read_csv_roundtrip():
    text = (
        "meter_id,customer,tinh,kwh,timestamp\n"
        "CT-HN-9,Lê Bình,Hà Nội,42.0,2026-06-01T00:00:00Z\n"
    )
    rows = read_csv(text)
    assert rows == [
        {
            "meter_id": "CT-HN-9",
            "customer": "Lê Bình",
            "tinh": "Hà Nội",
            "kwh": "42.0",
            "timestamp": "2026-06-01T00:00:00Z",
        }
    ]
    valid, errors = transform_batch(rows)
    assert errors == []
    assert valid[0]["kwh"] == 42.0
