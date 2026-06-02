"""Chuỗi sự kiện tất định dùng cho unit test (event-time epoch-ms).

T0 = 0ms để dễ tính toán window. Mỗi helper dựng một kịch bản rõ ràng.
"""

from __future__ import annotations

from src.streaming.models import Metric, SensorReading

FARM = "Đà Lạt"
DEV = "dev-test-01"
MINUTE = 60_000


def _r(metric: Metric, value: float, t_ms: int) -> SensorReading:
    return SensorReading(device_id=DEV, farm=FARM, metric=metric, value=value, event_time_ms=t_ms)


def tumbling_avg_sequence() -> list[SensorReading]:
    """Hai tumbling window 60s cho nhiệt độ.

    Window [0,60s): các giá trị 10, 20, 30 -> avg = 20.0
    Window [60s,120s): các giá trị 40, 60   -> avg = 50.0
    Tất cả < ngưỡng 35? Không — nhưng ở đây ta CHỈ kiểm tra trung bình window,
    nên dùng metric DO_AM_KK (không có rule alert) để tách bạch.
    """
    return [
        _r(Metric.DO_AM_KK, 10.0, 0),
        _r(Metric.DO_AM_KK, 20.0, 20_000),
        _r(Metric.DO_AM_KK, 30.0, 59_000),
        _r(Metric.DO_AM_KK, 40.0, 60_000),
        _r(Metric.DO_AM_KK, 60.0, 90_000),
    ]


def sustained_breach_sequence() -> list[SensorReading]:
    """Nhiệt độ > 35°C liên tục từ 0s đến 120s -> phải có SUSTAINED_HIGH tại 120s.

    sustained_breach_ms mặc định = 120_000.
    """
    return [
        _r(Metric.NHIET_DO, 36.0, 0),
        _r(Metric.NHIET_DO, 37.0, 30_000),
        _r(Metric.NHIET_DO, 38.0, 60_000),
        _r(Metric.NHIET_DO, 36.5, 90_000),
        _r(Metric.NHIET_DO, 39.0, 120_000),  # đủ 120s -> fire
        _r(Metric.NHIET_DO, 40.0, 150_000),  # vẫn vi phạm nhưng KHÔNG fire lại
    ]


def breach_reset_sequence() -> list[SensorReading]:
    """Vi phạm rồi HẠ xuống dưới ngưỡng (reset), sau đó vi phạm lại chưa đủ lâu.

    -> KHÔNG được có SUSTAINED_HIGH.
    """
    return [
        _r(Metric.NHIET_DO, 36.0, 0),
        _r(Metric.NHIET_DO, 37.0, 60_000),
        _r(Metric.NHIET_DO, 20.0, 90_000),  # hạ nhiệt -> reset keyed-state
        _r(Metric.NHIET_DO, 36.0, 120_000),  # vi phạm lại, mốc mới
        _r(Metric.NHIET_DO, 36.0, 180_000),  # mới 60s kể từ mốc mới -> chưa fire
    ]


def late_event_sequence() -> list[SensorReading]:
    """Sự kiện đến muộn: sau khi watermark tiến xa, một event quá khứ bị DROP.

    allowed_lateness mặc định = 10_000ms.
    Sau event tại 200_000ms, watermark = 190_000ms.
    Event tại 50_000ms < watermark -> late, bị drop.
    """
    return [
        _r(Metric.DO_AM_KK, 50.0, 100_000),
        _r(Metric.DO_AM_KK, 55.0, 200_000),  # đẩy watermark lên 190_000
        _r(Metric.DO_AM_KK, 99.0, 50_000),  # LATE -> drop
    ]
