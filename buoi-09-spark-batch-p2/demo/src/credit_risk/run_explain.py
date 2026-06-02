"""Entry point chỉ DUMP physical plan của big join (không ghi gold).

python -m credit_risk.run_explain
"""

from __future__ import annotations

from .config import Config
from .main import build_gold
from .spark_session import build_spark


def main() -> int:
    cfg = Config.from_env()
    spark = build_spark(cfg, app_name="credit-risk-explain")
    try:
        build_gold(spark, cfg, explain_only=True)
    finally:
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
