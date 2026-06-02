"""Lắp ráp DAG capstone P1: gen -> bronze -> silver -> DQ gate -> gold.

Đây là nơi định nghĩa các Task cụ thể và phụ thuộc giữa chúng. Tách khỏi
runner.py để runner thuần tuý (chỉ biết thực thi DAG bất kỳ).
"""

from __future__ import annotations

import pandas as pd

from dulichviet.config import SETTINGS
from dulichviet.orchestration.dag import DAG, Context, Task
from dulichviet.quality.checks import run_quality_checks
from dulichviet.sources.generate_sources import generate_all
from dulichviet.transforms.bronze import build_bronze
from dulichviet.transforms.silver import build_silver
from dulichviet.warehouse import build_gold, connect, register_silver


def _task_gen(ctx: Context) -> object:
    paths = generate_all()
    ctx.set("sources", paths)
    return paths


def _task_bronze(ctx: Context) -> object:
    paths = build_bronze()
    ctx.set("bronze", paths)
    return paths


def _task_silver(ctx: Context) -> object:
    paths = build_silver()
    # đọc lại silver vào memory cho DQ + gold (tránh đọc parquet nhiều lần).
    silver = {name: pd.read_parquet(p) for name, p in paths.items()}
    ctx.set("silver_paths", paths)
    ctx.set("silver", silver)
    return paths


def _task_dq_gate(ctx: Context) -> object:
    silver = ctx.get("silver")
    report = run_quality_checks(silver, run_date=SETTINGS.run_date)
    ctx.set("dq_report", report)
    return report  # runner đọc .passed để quyết định gate


def _task_gold(ctx: Context) -> object:
    con = connect()
    try:
        register_silver(con)
        marts = build_gold(con)
    finally:
        con.close()
    ctx.set("gold", marts)
    return marts


def build_pipeline() -> DAG:
    dag = DAG()
    dag.add(Task("gen_sources", _task_gen, deps=[], retries=1))
    dag.add(Task("bronze", _task_bronze, deps=["gen_sources"], retries=2))
    dag.add(Task("silver", _task_silver, deps=["bronze"], retries=2))
    dag.add(Task("dq_gate", _task_dq_gate, deps=["silver"], is_gate=True))
    dag.add(Task("gold", _task_gold, deps=["dq_gate"], retries=1))
    return dag
