"""Sinh sự kiện cảm biến cho nông trại — producer.

Hai chế độ:
  * `--to kafka`  : đẩy JSON vào topic Kafka (cần cluster + kafka-python).
  * `--to stdout` : in JSON-lines ra stdout (dùng cho simulator, không cần infra).

Chuỗi sự kiện được sinh CÓ CHỦ ĐÍCH để tạo alert:
  - độ ẩm đất tụt < ngưỡng  -> LOW_THRESHOLD (cảnh báo tưới)
  - nhiệt độ vượt ngưỡng kéo dài -> HIGH_THRESHOLD + SUSTAINED_HIGH
  - chèn một sự kiện ĐẾN MUỘN (out-of-order) để minh hoạ watermark/late drop.
"""

from __future__ import annotations

import argparse
import random
import sys
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

from .models import Metric, SensorReading

FARMS = ["Đà Lạt", "Lâm Đồng", "Đơn Dương"]
DEVICES = {
    "Đà Lạt": "dev-dl-01",
    "Lâm Đồng": "dev-ld-01",
    "Đơn Dương": "dev-dd-01",
}


def scripted_readings(seed: int = 42) -> Iterator[SensorReading]:
    """Sinh chuỗi sự kiện tất định (deterministic) bảo đảm có đủ loại alert.

    Trục thời gian bắt đầu từ T0, mỗi metric phát mỗi 30 giây.
    """
    rng = random.Random(seed)
    t0 = datetime(2026, 6, 1, 6, 0, 0, tzinfo=timezone.utc)

    def at(sec: int) -> int:
        return int((t0 + timedelta(seconds=sec)).timestamp() * 1000)

    farm = "Đà Lạt"
    dev = DEVICES[farm]

    # 1) Nhiệt độ vượt 35°C liên tục 0..150s -> sustained (>=120s) + high tức thời
    for sec in range(0, 180, 30):
        val = 36.0 + rng.uniform(0, 2.0)  # luôn > 35
        yield SensorReading(
            device_id=dev, farm=farm, metric=Metric.NHIET_DO, value=val, event_time_ms=at(sec)
        )

    # 2) Độ ẩm đất tụt dần xuống dưới 30% -> low threshold
    for i, sec in enumerate(range(0, 180, 30)):
        val = 45.0 - i * 4.0  # 45,41,...,25 -> cuối kỳ < 30
        yield SensorReading(
            device_id=dev, farm=farm, metric=Metric.DO_AM_DAT, value=val, event_time_ms=at(sec)
        )

    # 3) Một sự kiện ĐẾN MUỘN: event-time lùi sâu về quá khứ -> bị drop (late)
    yield SensorReading(
        device_id=dev, farm=farm, metric=Metric.NHIET_DO, value=30.0, event_time_ms=at(-300)
    )

    # 4) Vài farm khác cho phong phú (trong ngưỡng, không alert)
    for sec in range(0, 120, 30):
        for f in ("Lâm Đồng", "Đơn Dương"):
            yield SensorReading(
                device_id=DEVICES[f],
                farm=f,
                metric=Metric.DO_AM_KK,
                value=70.0 + rng.uniform(-5, 5),
                event_time_ms=at(sec),
            )


def _emit_stdout(readings: Iterator[SensorReading]) -> int:
    n = 0
    for r in readings:
        sys.stdout.write(r.model_dump_json() + "\n")
        n += 1
    return n


def _emit_kafka(readings: Iterator[SensorReading], bootstrap: str, topic: str) -> int:
    from kafka import KafkaProducer  # import trễ: chỉ cần khi thật sự gửi Kafka

    producer = KafkaProducer(
        bootstrap_servers=bootstrap,
        value_serializer=lambda v: v.encode("utf-8"),
        key_serializer=lambda v: v.encode("utf-8"),
    )
    n = 0
    for r in readings:
        producer.send(topic, key=f"{r.farm}|{r.metric.value}", value=r.model_dump_json())
        n += 1
    producer.flush()
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Sinh sự kiện cảm biến nông trại")
    p.add_argument("--to", choices=["stdout", "kafka"], default="stdout")
    p.add_argument("--bootstrap", default="localhost:9092")
    p.add_argument("--topic", default="sensor-readings")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    readings = scripted_readings(seed=args.seed)
    if args.to == "kafka":
        n = _emit_kafka(readings, args.bootstrap, args.topic)
        sys.stderr.write(f"Đã gửi {n} sự kiện vào Kafka topic '{args.topic}'.\n")
    else:
        n = _emit_stdout(readings)
        sys.stderr.write(f"Đã in {n} sự kiện ra stdout (JSON-lines).\n")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
