"""Runner chạy DAG theo toposort, có retries và DQ gate halt; emit lineage.json.

Luồng chuẩn capstone:
  gen -> bronze -> silver -> dq_batch(GATE) -> gold -> stream(GATE) -> publish_serving

Nếu một GATE trả về ok=False, runner dừng ngay (các task sau bị 'skipped').
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from dulichviet import config, lineage
from dulichviet.batch import generate_sources, pipeline
from dulichviet.orchestration.dag import Task, toposort
from dulichviet.quality import checks
from dulichviet.streaming import processor, producer, run_stream


@dataclass
class RunReport:
    order: list[str]
    executed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    halted: bool = False
    halted_at: str | None = None
    results: dict[str, Any] = field(default_factory=dict)
    attempts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "order": self.order,
            "executed": self.executed,
            "skipped": self.skipped,
            "halted": self.halted,
            "halted_at": self.halted_at,
            "attempts": self.attempts,
        }


def run_dag(tasks: list[Task], ctx: dict | None = None) -> RunReport:
    """Thực thi DAG. ctx là bộ nhớ chia sẻ giữa các task."""
    ctx = ctx if ctx is not None else {}
    order = toposort(tasks)
    by_id = {t.id: t for t in tasks}
    report = RunReport(order=order)

    for tid in order:
        if report.halted:
            report.skipped.append(tid)
            continue
        task = by_id[tid]
        attempt = 0
        while True:
            attempt += 1
            report.attempts[tid] = attempt
            try:
                result = task.fn(ctx)
                report.results[tid] = result
                report.executed.append(tid)
                if task.is_gate:
                    ok = _gate_ok(result)
                    if not ok:
                        report.halted = True
                        report.halted_at = tid
                        logger.warning("GATE thất bại tại {} -> HALT DAG", tid)
                break
            except Exception as exc:  # noqa: BLE001 - runner phải bắt mọi lỗi task
                if attempt <= task.retries:
                    logger.warning("Task {} lỗi (lần {}), thử lại: {}", tid, attempt, exc)
                    continue
                report.halted = True
                report.halted_at = tid
                report.results[tid] = {"error": str(exc)}
                logger.error("Task {} lỗi vĩnh viễn -> HALT: {}", tid, exc)
                break
    return report


def _gate_ok(result: Any) -> bool:
    if isinstance(result, dict):
        return bool(result.get("passed", True))
    if hasattr(result, "passed"):
        return bool(result.passed)
    return True


# --------- Định nghĩa các task của capstone ---------


def build_capstone_tasks(n_bookings: int = 600, n_events: int = 300) -> list[Task]:
    def t_gen(ctx: dict):
        ctx["counts"] = generate_sources.generate(n_bookings=n_bookings)
        return ctx["counts"]

    def t_bronze(ctx: dict):
        con = pipeline.connect()
        ctx["con"] = con
        pipeline.build_bronze(con)
        return {"ok": True}

    def t_silver(ctx: dict):
        pipeline.build_silver(ctx["con"])
        return {"ok": True}

    def t_dq_batch(ctx: dict):
        # gold cần có để check gold_matches_silver -> tạm build gold trước DQ thì sai trình tự,
        # nên DQ ở đây chỉ check silver; check gold làm trong gate sau gold.
        gate = checks.run_batch_gate_silver_only(ctx["con"])
        ctx["dq_silver"] = gate.to_dict()
        return gate.to_dict()

    def t_gold(ctx: dict):
        pipeline.build_gold(ctx["con"])
        pipeline.export_marts(ctx["con"])
        return {"ok": True}

    def t_dq_gold(ctx: dict):
        gate = checks.run_batch_gate(ctx["con"])
        ctx["dq_batch"] = gate.to_dict()
        return gate.to_dict()

    def t_stream(ctx: dict):
        events = producer.simulate_events(n=n_events)
        gate = checks.run_stream_gate(events)
        if gate.passed:
            snap = processor.overall_snapshot(events)
            run_stream.persist_snapshot(snap)
            ctx["stream_snapshot"] = snap
        ctx["dq_stream"] = gate.to_dict()
        return gate.to_dict()

    def t_publish_serving(ctx: dict):
        # marts parquet + live_kpi.json đã sẵn -> chỉ emit lineage.
        lg = lineage.default_lineage()
        path = lg.save()
        if "con" in ctx:
            ctx["con"].close()
        return {"ok": True, "lineage": path}

    return [
        Task("gen", t_gen),
        Task("bronze", t_bronze, deps=["gen"], retries=1),
        Task("silver", t_silver, deps=["bronze"]),
        Task("dq_batch", t_dq_batch, deps=["silver"], is_gate=True),
        Task("gold", t_gold, deps=["dq_batch"]),
        Task("dq_gold", t_dq_gold, deps=["gold"], is_gate=True),
        Task("stream", t_stream, deps=["gold"], is_gate=True),
        Task("publish_serving", t_publish_serving, deps=["dq_gold", "stream"]),
    ]


def run_all(n_bookings: int = 600, n_events: int = 300) -> RunReport:
    config.ensure_dirs()
    tasks = build_capstone_tasks(n_bookings=n_bookings, n_events=n_events)
    report = run_dag(tasks)
    logger.info("DAG xong. executed={} halted={}", report.executed, report.halted)
    return report


if __name__ == "__main__":
    rep = run_all()
    print(rep.to_dict())
