"""Simulator — chạy TOÀN BỘ logic streaming KHÔNG cần Flink/Kafka.

Replay chuỗi sự kiện từ `generate_sensors.scripted_readings` qua đúng module
`windowing.StreamProcessor` mà Flink job hiện thực. In ra:
  * trung bình tumbling window theo (farm, metric)
  * các Alert đã phát (low/high/sustained)
  * số sự kiện đến muộn bị DROP (watermark)

Mục tiêu: demo luôn reproducible — `make simulate` chạy được ở mọi máy.
"""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from .config import Settings
from .generate_sensors import scripted_readings
from .windowing import StreamProcessor


def _fmt_ts(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%H:%M:%S")


def run(seed: int = 42) -> int:
    """Chạy simulator, trả về số alert đã phát (tiện cho test/CI)."""
    settings = Settings()
    proc = StreamProcessor(settings=settings)

    logger.info("=== NôngTrạiThôngMinh — Flink stream SIMULATOR (no infra) ===")
    logger.info(
        "Tumbling={}s, Sliding={}/{}s, allowed_lateness={}s, sustained>={}s",
        settings.windows.tumbling_size_ms // 1000,
        settings.windows.sliding_size_ms // 1000,
        settings.windows.sliding_slide_ms // 1000,
        settings.windows.allowed_lateness_ms // 1000,
        settings.windows.sustained_breach_ms // 1000,
    )

    all_alerts = []
    for r in scripted_readings(seed=seed):
        for a in proc.process(r):
            all_alerts.append(a)
            logger.warning("ALERT {}", a)

    logger.info("--- Trung bình tumbling window (farm/metric @window) ---")
    for (farm, metric, w_start), avg in proc.tumbling_averages().items():
        logger.info("  {}/{} @{} -> {:.2f}", farm, metric, _fmt_ts(w_start), avg)

    logger.info(
        "Tổng kết: {} alert | {} sự kiện đến muộn bị DROP | watermark cuối = {}",
        len(all_alerts),
        proc.dropped_late,
        _fmt_ts(proc.watermark_ms),
    )
    return len(all_alerts)


def main() -> int:  # pragma: no cover - entrypoint
    run()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
