"""Cấu hình pipeline — đọc từ biến môi trường (.env) với giá trị mặc định an toàn.

Tất cả tham số runtime gom về 1 chỗ để dễ tune (xem README -> Tuning checklist).
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _get_int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    return int(raw) if raw not in (None, "") else default


def _get_bool(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in ("1", "true", "yes", "y", "on")


def _get_str(key: str, default: str) -> str:
    raw = os.environ.get(key)
    return raw if raw not in (None, "") else default


@dataclass(frozen=True)
class Config:
    # ----- Sinh dữ liệu -----
    num_customers: int = 2000
    num_transactions: int = 200_000
    num_vip_customers: int = 5  # "hot key" gây skew
    random_seed: int = 42

    # ----- Đường dẫn -----
    data_dir: str = "./data"

    # ----- Spark -----
    spark_master: str = "local[*]"
    shuffle_partitions: int = 8
    aqe_enabled: bool = True

    # ----- Xử lý skew -----
    salt_buckets: int = 8

    # ----- Tham số nghiệp vụ rủi ro -----
    rolling_short_days: int = 30
    rolling_long_days: int = 90

    @classmethod
    def from_env(cls) -> Config:
        return cls(
            num_customers=_get_int("NUM_CUSTOMERS", 2000),
            num_transactions=_get_int("NUM_TRANSACTIONS", 200_000),
            num_vip_customers=_get_int("NUM_VIP_CUSTOMERS", 5),
            random_seed=_get_int("RANDOM_SEED", 42),
            data_dir=_get_str("DATA_DIR", "./data"),
            spark_master=_get_str("SPARK_MASTER", "local[*]"),
            shuffle_partitions=_get_int("SHUFFLE_PARTITIONS", 8),
            aqe_enabled=_get_bool("AQE_ENABLED", True),
            salt_buckets=_get_int("SALT_BUCKETS", 8),
        )

    # ----- Đường dẫn dẫn xuất (giúp code gọn) -----
    @property
    def customers_path(self) -> str:
        return f"{self.data_dir}/customers"

    @property
    def accounts_path(self) -> str:
        return f"{self.data_dir}/accounts"

    @property
    def transactions_path(self) -> str:
        return f"{self.data_dir}/transactions"

    @property
    def loans_path(self) -> str:
        return f"{self.data_dir}/loans"

    @property
    def bureau_path(self) -> str:
        return f"{self.data_dir}/credit_bureau"

    @property
    def gold_features_path(self) -> str:
        return f"{self.data_dir}/gold/feature_table"

    @property
    def gold_risk_path(self) -> str:
        return f"{self.data_dir}/gold/risk_scores"
