"""Entry point sinh dữ liệu: python -m credit_risk.run_generate."""

from __future__ import annotations

from loguru import logger

from .config import Config
from .generate_data import generate
from .spark_session import build_spark


def main() -> int:
    cfg = Config.from_env()
    spark = build_spark(cfg, app_name="credit-risk-generate")
    try:
        generate(spark, cfg)
        logger.info("Hoàn tất sinh dữ liệu.")
    finally:
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
