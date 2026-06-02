"""Orchestrator: ingest -> enrich -> aggregate.

Chạy local:
    python -m cdr_batch.jobs.main --stage all
hoặc spark-submit (xem README):
    spark-submit src/cdr_batch/jobs/main.py --stage all
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from loguru import logger

# Cho phép `spark-submit src/cdr_batch/jobs/main.py` (chạy như file rời) tìm thấy package.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cdr_batch.config import Config  # noqa: E402
from cdr_batch.jobs import aggregate, enrich, ingest  # noqa: E402
from cdr_batch.spark_session import build_spark  # noqa: E402


def _write_summary(cfg: Config, tables: dict) -> None:
    """Ghi một CSV tóm tắt nhỏ (gom 1 file) để xem nhanh không cần Spark."""
    summary = tables["arpu_by_plan"]
    summary.coalesce(1).write.mode("overwrite").option("header", True).csv(str(cfg.summary_csv_dir))
    logger.info("Đã ghi summary CSV -> {}", cfg.summary_csv_dir)


def main() -> None:
    p = argparse.ArgumentParser(description="ViettelX CDR batch pipeline")
    p.add_argument(
        "--stage",
        choices=["ingest", "enrich", "aggregate", "all"],
        default="all",
        help="Stage cần chạy",
    )
    p.add_argument("--show", action="store_true", help="In KPI ra console")
    args = p.parse_args()

    cfg = Config()
    spark = build_spark("viettelx-cdr-batch", cfg)
    logger.info("Spark UI: {}", spark.sparkContext.uiWebUrl)
    t0 = time.time()

    bronze = enriched = None
    tables: dict = {}

    if args.stage in ("ingest", "all"):
        logger.info(">>> INGEST: raw csv -> bronze parquet (partition theo ngay)")
        bronze = ingest.run_ingest(spark, cfg)

    if args.stage in ("enrich", "all"):
        logger.info(">>> ENRICH: broadcast join dim + peak/offpeak -> silver")
        enriched = enrich.run_enrich(spark, cfg, bronze)

    if args.stage in ("aggregate", "all"):
        logger.info(">>> AGGREGATE: tính KPI gold")
        tables = aggregate.run_aggregate(spark, cfg, enriched)
        _write_summary(cfg, tables)
        if args.show:
            for name, tbl in tables.items():
                logger.info("=== {} ===", name)
                tbl.show(10, truncate=False)

    logger.success("Hoàn tất stage={} trong {:.1f}s", args.stage, time.time() - t0)
    logger.info("Gold parquet: {}", cfg.gold_dir)
    spark.stop()


if __name__ == "__main__":
    main()
