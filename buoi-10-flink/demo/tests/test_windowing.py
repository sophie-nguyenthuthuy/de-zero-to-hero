"""Unit test lõi windowing — KHÔNG cần Flink/Kafka.

Kiểm tra chính xác: trung bình tumbling/sliding window, sustained-breach alert,
reset keyed-state, và late-event drop theo watermark.
"""

from __future__ import annotations

import math

from src.streaming.config import Settings
from src.streaming.models import AlertKind, Metric
from src.streaming.windowing import (
    StreamProcessor,
    run_stream,
    sliding_windows_for,
    window_start,
)

from tests.fixtures import sequences as seq

FARM = seq.FARM


# --------------------------------------------------------------------------- #
# window helpers
# --------------------------------------------------------------------------- #
def test_window_start_aligns_to_epoch():
    assert window_start(0, 60_000) == 0
    assert window_start(59_999, 60_000) == 0
    assert window_start(60_000, 60_000) == 60_000
    assert window_start(125_000, 60_000) == 120_000


def test_sliding_windows_membership():
    # size=60s, slide=30s; ts=45s thuộc 2 cửa sổ: [0,60) và [30,90)
    wins = sliding_windows_for(45_000, 60_000, 30_000)
    assert wins == [(0, 60_000), (30_000, 90_000)]


# --------------------------------------------------------------------------- #
# tumbling average
# --------------------------------------------------------------------------- #
def test_tumbling_window_averages_exact():
    proc, _ = run_stream(seq.tumbling_avg_sequence())
    avgs = proc.tumbling_averages()
    key0 = (FARM, Metric.DO_AM_KK.value, 0)
    key1 = (FARM, Metric.DO_AM_KK.value, 60_000)
    assert math.isclose(avgs[key0], 20.0)  # (10+20+30)/3
    assert math.isclose(avgs[key1], 50.0)  # (40+60)/2


# --------------------------------------------------------------------------- #
# sliding average
# --------------------------------------------------------------------------- #
def test_sliding_window_average_overlap():
    proc, _ = run_stream(seq.tumbling_avg_sequence())
    sl = proc.sliding_averages()
    # cửa sổ [0,60): chứa 10,20,30 -> avg 20.0
    assert math.isclose(sl[(FARM, Metric.DO_AM_KK.value, 0)], 20.0)
    # cửa sổ [30,90): chứa 30,40,60 (ts=59000,60000,90000? ) kiểm tra tồn tại
    k = (FARM, Metric.DO_AM_KK.value, 30_000)
    assert k in sl
    # [30,90) chứa event tại 59_000(30), 60_000(40) -> avg 35.0
    assert math.isclose(sl[k], 35.0)


# --------------------------------------------------------------------------- #
# sustained breach (keyed state / CEP)
# --------------------------------------------------------------------------- #
def test_sustained_breach_fires_once():
    _, alerts = run_stream(seq.sustained_breach_sequence())
    sustained = [a for a in alerts if a.kind is AlertKind.SUSTAINED_HIGH]
    assert len(sustained) == 1  # chỉ fire MỘT lần dù vi phạm tiếp diễn
    a = sustained[0]
    assert a.metric is Metric.NHIET_DO
    assert a.window_start_ms == 0
    assert a.window_end_ms == 120_000  # đúng thời điểm đủ 120s


def test_high_threshold_fires_each_breach():
    _, alerts = run_stream(seq.sustained_breach_sequence())
    highs = [a for a in alerts if a.kind is AlertKind.HIGH_THRESHOLD]
    # 6 reading đều > 35°C -> 6 alert tức thời
    assert len(highs) == 6


def test_breach_reset_prevents_sustained():
    _, alerts = run_stream(seq.breach_reset_sequence())
    sustained = [a for a in alerts if a.kind is AlertKind.SUSTAINED_HIGH]
    assert sustained == []  # đã reset, mốc mới chưa đủ lâu


# --------------------------------------------------------------------------- #
# low threshold (độ ẩm đất -> tưới)
# --------------------------------------------------------------------------- #
def test_low_threshold_soil_moisture():
    from src.streaming.models import SensorReading

    readings = [
        SensorReading(
            device_id="d", farm=FARM, metric=Metric.DO_AM_DAT, value=25.0, event_time_ms=0
        )
    ]
    _, alerts = run_stream(readings)
    lows = [a for a in alerts if a.kind is AlertKind.LOW_THRESHOLD]
    assert len(lows) == 1
    assert lows[0].observed == 25.0
    assert lows[0].threshold == 30.0


# --------------------------------------------------------------------------- #
# late-event drop theo watermark
# --------------------------------------------------------------------------- #
def test_late_event_dropped():
    proc, _ = run_stream(seq.late_event_sequence())
    assert proc.dropped_late == 1
    # event muộn (value=99 @50s) KHÔNG được tính vào window nào
    avgs = proc.tumbling_averages()
    for v in avgs.values():
        assert v != 99.0


def test_watermark_advances_with_max_event():
    settings = Settings()
    proc = StreamProcessor(settings=settings)
    for r in seq.late_event_sequence():
        proc.process(r)
    # max event = 200_000, allowed_lateness = 10_000 -> watermark = 190_000
    assert proc.watermark_ms == 200_000 - settings.windows.allowed_lateness_ms
