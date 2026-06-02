"""Cấu hình tập trung cho job streaming (đọc từ biến môi trường).

Giữ MỌI hằng số dùng chung giữa Flink job, simulator và pure-logic ở một nơi
để test và cluster cùng hành xử giống nhau.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _getenv_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw not in (None, "") else default


def _getenv_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw not in (None, "") else default


@dataclass(frozen=True)
class Thresholds:
    """Ngưỡng cảnh báo theo từng metric (đơn vị thực tế)."""

    # độ ẩm đất < 30% -> cần tưới
    do_am_dat_low: float = _getenv_float("THR_DO_AM_DAT_LOW", 30.0)
    # nhiệt độ > 35°C -> nóng; nếu KÉO DÀI -> cảnh báo nghiêm trọng
    nhiet_do_high: float = _getenv_float("THR_NHIET_DO_HIGH", 35.0)
    # pH ngoài [5.5, 7.5] coi là bất thường (dùng low/high)
    ph_low: float = _getenv_float("THR_PH_LOW", 5.5)
    ph_high: float = _getenv_float("THR_PH_HIGH", 7.5)


@dataclass(frozen=True)
class WindowConfig:
    """Tham số window + watermark (millisecond)."""

    tumbling_size_ms: int = _getenv_int("WIN_TUMBLING_MS", 60_000)  # 1 phút
    sliding_size_ms: int = _getenv_int("WIN_SLIDING_SIZE_MS", 60_000)  # 1 phút
    sliding_slide_ms: int = _getenv_int("WIN_SLIDING_SLIDE_MS", 30_000)  # trượt 30s
    # độ trễ watermark cho phép (bounded out-of-orderness)
    allowed_lateness_ms: int = _getenv_int("WIN_ALLOWED_LATENESS_MS", 10_000)
    # cảnh báo "kéo dài": vượt ngưỡng liên tục >= ngần này (ms event-time)
    sustained_breach_ms: int = _getenv_int("ALERT_SUSTAINED_MS", 120_000)  # 2 phút


@dataclass(frozen=True)
class KafkaConfig:
    bootstrap_servers: str = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
    topic_readings: str = os.getenv("KAFKA_TOPIC_READINGS", "sensor-readings")
    topic_alerts: str = os.getenv("KAFKA_TOPIC_ALERTS", "sensor-alerts")
    group_id: str = os.getenv("KAFKA_GROUP_ID", "flink-smartfarm")


@dataclass(frozen=True)
class Settings:
    thresholds: Thresholds = field(default_factory=Thresholds)
    windows: WindowConfig = field(default_factory=WindowConfig)
    kafka: KafkaConfig = field(default_factory=KafkaConfig)


SETTINGS = Settings()
