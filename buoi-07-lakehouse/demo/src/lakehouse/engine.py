"""Lớp engine trừu tượng cho đường chạy LOCAL.

Mục tiêu: chạy được toàn bộ medallion KHÔNG cần Docker. Hai backend:

  SparkEngine  — PySpark + Apache Iceberg (hadoop catalog cục bộ). Có time travel,
                 MERGE, partition THẬT trên Iceberg. Dùng khi máy có pyspark + Java.

  DuckEngine   — DuckDB + Parquet trên thư mục cục bộ. KHÔNG có Iceberg nhưng vẫn thể
                 hiện ĐỦ logic medallion: append bronze, MERGE/upsert silver (qua
                 transforms.merge_upsert), partition silver theo (province, month) bằng
                 thư mục Hive-style, và gold aggregates. Là fallback luôn chạy được.

`get_engine()` chọn theo CONFIG.engine ("auto" -> spark nếu có, không thì duckdb).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd
from loguru import logger

from lakehouse import transforms
from lakehouse.config import CONFIG


class Engine(ABC):
    name: str

    # --- bronze ---
    @abstractmethod
    def write_bronze(self, df: pd.DataFrame, table: str) -> None: ...

    @abstractmethod
    def read_bronze(self, table: str) -> pd.DataFrame: ...

    # --- silver (có MERGE upsert) ---
    @abstractmethod
    def upsert_silver(self, source: pd.DataFrame, table: str, keys: list[str]) -> None: ...

    @abstractmethod
    def read_silver(self, table: str) -> pd.DataFrame: ...

    # --- gold ---
    @abstractmethod
    def write_gold(self, df: pd.DataFrame, table: str) -> None: ...

    @abstractmethod
    def read_gold(self, table: str) -> pd.DataFrame: ...

    def close(self) -> None:  # noqa: B027  # hook no-op, subclass override nếu cần
        pass


# ===========================================================================
# DuckDB + Parquet engine (fallback luôn chạy được)
# ===========================================================================
class DuckEngine(Engine):
    name = "duckdb"

    def __init__(self, warehouse: Path | None = None):
        import duckdb  # noqa: PLC0415

        self.wh = warehouse or CONFIG.local_warehouse
        self.wh.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect()
        logger.info("DuckEngine: warehouse cục bộ tại {}", self.wh)

    def _dir(self, layer: str, table: str) -> Path:
        p = self.wh / layer / table
        p.mkdir(parents=True, exist_ok=True)
        return p

    # --- bronze: APPEND-only (mỗi batch là 1 file parquet, schema-on-read tối thiểu) ---
    def write_bronze(self, df: pd.DataFrame, table: str) -> None:
        d = self._dir("bronze", table)
        n = len(list(d.glob("part-*.parquet")))
        out = d / f"part-{n:04d}.parquet"
        df.to_parquet(out, index=False)
        logger.info("bronze.{}: append {} dòng -> {}", table, len(df), out.name)

    def read_bronze(self, table: str) -> pd.DataFrame:
        d = self._dir("bronze", table)
        files = sorted(d.glob("part-*.parquet"))
        if not files:
            return pd.DataFrame()
        return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)

    # --- silver: MERGE upsert theo key, ghi partition Hive-style (province/month) ---
    def upsert_silver(self, source: pd.DataFrame, table: str, keys: list[str]) -> None:
        existing = self.read_silver(table)
        if existing.empty:
            merged = source.copy()
        else:
            merged = transforms.merge_upsert(existing, source)
        logger.info(
            "silver.{}: MERGE upsert key={} -> {} dòng (từ {} cũ + {} mới)",
            table,
            keys,
            len(merged),
            len(existing),
            len(source),
        )
        self._write_silver_partitioned(merged, table)

    def _write_silver_partitioned(self, df: pd.DataFrame, table: str) -> None:
        d = self._dir("silver", table)
        # xoá dữ liệu cũ (rewrite snapshot mới) — mô phỏng overwrite sau MERGE
        for old in d.glob("**/*.parquet"):
            old.unlink()
        if df.empty:
            return
        part_cols = ["province", "month"]
        for keys_vals, grp in df.groupby(part_cols):
            province, month = keys_vals
            safe_prov = str(province).replace("/", "_").replace(" ", "_")
            pdir = d / f"province={safe_prov}" / f"month={month}"
            pdir.mkdir(parents=True, exist_ok=True)
            grp.to_parquet(pdir / "data.parquet", index=False)

    def read_silver(self, table: str) -> pd.DataFrame:
        d = self._dir("silver", table)
        files = sorted(d.glob("**/*.parquet"))
        if not files:
            return pd.DataFrame()
        return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)

    # --- gold ---
    def write_gold(self, df: pd.DataFrame, table: str) -> None:
        d = self._dir("gold", table)
        df.to_parquet(d / "data.parquet", index=False)
        logger.info("gold.{}: ghi {} dòng", table, len(df))

    def read_gold(self, table: str) -> pd.DataFrame:
        f = self._dir("gold", table) / "data.parquet"
        return pd.read_parquet(f) if f.exists() else pd.DataFrame()


# ===========================================================================
# Spark + Iceberg engine (đầy đủ time travel / MERGE / partition thật)
# ===========================================================================
class SparkEngine(Engine):
    name = "spark-iceberg"

    def __init__(self):
        from lakehouse.spark_session import build_spark  # noqa: PLC0415

        self.spark = build_spark()
        self.cat = CONFIG.catalog_name
        for ns in (CONFIG.db_bronze, CONFIG.db_silver, CONFIG.db_gold):
            self.spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {self.cat}.{ns}")
        logger.info("SparkEngine sẵn sàng (catalog={})", self.cat)

    def _sdf(self, df: pd.DataFrame):
        return self.spark.createDataFrame(df)

    def write_bronze(self, df: pd.DataFrame, table: str) -> None:
        fq = f"{self.cat}.{CONFIG.db_bronze}.{table}"
        sdf = self._sdf(df)
        if not self.spark.catalog.tableExists(fq):
            sdf.writeTo(fq).create()
        else:
            sdf.writeTo(fq).append()
        logger.info("bronze.{}: append {} dòng (Iceberg)", table, len(df))

    def read_bronze(self, table: str) -> pd.DataFrame:
        return self.spark.table(f"{self.cat}.{CONFIG.db_bronze}.{table}").toPandas()

    def upsert_silver(self, source: pd.DataFrame, table: str, keys: list[str]) -> None:
        fq = f"{self.cat}.{CONFIG.db_silver}.{table}"
        src = self._sdf(source)
        if not self.spark.catalog.tableExists(fq):
            (src.writeTo(fq).partitionedBy("province", "month").create())
            logger.info("silver.{}: tạo bảng Iceberg partition (province, month)", table)
            return
        src.createOrReplaceTempView("_src_upsert")
        on = " AND ".join(f"t.{k} = s.{k}" for k in keys)
        self.spark.sql(
            f"""
            MERGE INTO {fq} t USING _src_upsert s ON {on}
            WHEN MATCHED THEN UPDATE SET *
            WHEN NOT MATCHED THEN INSERT *
            """
        )
        logger.info("silver.{}: MERGE upsert (Iceberg ACID) key={}", table, keys)

    def read_silver(self, table: str) -> pd.DataFrame:
        fq = f"{self.cat}.{CONFIG.db_silver}.{table}"
        if not self.spark.catalog.tableExists(fq):
            return pd.DataFrame()
        return self.spark.table(fq).toPandas()

    def write_gold(self, df: pd.DataFrame, table: str) -> None:
        fq = f"{self.cat}.{CONFIG.db_gold}.{table}"
        self._sdf(df).writeTo(fq).createOrReplace()
        logger.info("gold.{}: ghi {} dòng (Iceberg)", table, len(df))

    def read_gold(self, table: str) -> pd.DataFrame:
        return self.spark.table(f"{self.cat}.{CONFIG.db_gold}.{table}").toPandas()

    def close(self) -> None:  # pragma: no cover
        self.spark.stop()


# ===========================================================================
# Factory
# ===========================================================================
def get_engine() -> Engine:
    choice = CONFIG.engine
    if choice == "duckdb":
        return DuckEngine()
    if choice == "spark":
        return SparkEngine()

    # auto: ưu tiên Spark nếu import được, không thì DuckDB
    try:
        from lakehouse.spark_session import spark_available  # noqa: PLC0415

        if spark_available():
            try:
                return SparkEngine()
            except Exception as exc:  # pragma: no cover
                logger.warning("Không khởi tạo được Spark ({}), fallback DuckDB", exc)
    except Exception:  # pragma: no cover
        pass
    return DuckEngine()
