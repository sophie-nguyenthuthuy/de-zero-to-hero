"""Cấu hình tập trung, đọc từ biến môi trường (xem .env.example).

Không import thư viện Kafka ở đây để module này luôn unit-testable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(key: str, default: str) -> str:
    return os.environ.get(key, default)


@dataclass(frozen=True)
class PostgresConfig:
    """Thông tin kết nối tới Postgres nguồn (source DB)."""

    host: str = field(default_factory=lambda: _env("PG_HOST", "localhost"))
    port: int = field(default_factory=lambda: int(_env("PG_PORT", "5432")))
    db: str = field(default_factory=lambda: _env("PG_DB", "xeom"))
    user: str = field(default_factory=lambda: _env("PG_USER", "xeom"))
    password: str = field(default_factory=lambda: _env("PG_PASSWORD", "xeom_secret"))

    @property
    def dsn(self) -> str:
        return (
            f"host={self.host} port={self.port} dbname={self.db} "
            f"user={self.user} password={self.password}"
        )


@dataclass(frozen=True)
class KafkaConfig:
    """Cấu hình Kafka consumer/producer."""

    bootstrap_servers: str = field(
        default_factory=lambda: _env("KAFKA_BOOTSTRAP", "localhost:9092")
    )
    # Tên topic Debezium = <topic_prefix>.<schema>.<table>
    topic_prefix: str = field(default_factory=lambda: _env("CDC_TOPIC_PREFIX", "xeom"))
    schema: str = field(default_factory=lambda: _env("PG_SCHEMA", "public"))
    group_id: str = field(default_factory=lambda: _env("KAFKA_GROUP_ID", "trip-materializer"))
    # Topic dead-letter cho message lỗi parse
    dlq_topic: str = field(default_factory=lambda: _env("KAFKA_DLQ_TOPIC", "xeom.dlq.trips"))
    auto_offset_reset: str = field(default_factory=lambda: _env("KAFKA_OFFSET_RESET", "earliest"))

    def topic_for(self, table: str) -> str:
        """Tên topic Debezium cho 1 bảng nguồn."""
        return f"{self.topic_prefix}.{self.schema}.{table}"

    @property
    def trips_topic(self) -> str:
        return self.topic_for("trips")


@dataclass(frozen=True)
class AppConfig:
    pg: PostgresConfig = field(default_factory=PostgresConfig)
    kafka: KafkaConfig = field(default_factory=KafkaConfig)


def load_config() -> AppConfig:
    """Đọc cấu hình từ env. Gọi 1 lần ở entrypoint."""
    return AppConfig()
