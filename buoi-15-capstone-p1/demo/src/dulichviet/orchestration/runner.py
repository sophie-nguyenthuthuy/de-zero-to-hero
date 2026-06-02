"""Runner: thực thi DAG theo topological order, có retry + DQ gate + report.

Quy tắc:
  - Chạy task theo thứ tự topo.
  - Mỗi task có (1 + retries) lần thử; nếu vẫn ném exception -> status="failed".
  - Nếu một task có is_gate=True trả về object có .passed == False
    -> status="gate_failed".
  - Bất kỳ task nào "failed" / "gate_failed" sẽ khiến mọi task downstream
    (phụ thuộc trực tiếp/gián tiếp) bị "skipped".
  - Ghi lại metrics từng bước + report tổng vào data/reports/run_report.json.
"""

from __future__ import annotations

import json
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path

from loguru import logger

from dulichviet.config import SETTINGS
from dulichviet.orchestration.dag import DAG, Context, Task


@dataclass
class StepResult:
    name: str
    status: str  # success | failed | gate_failed | skipped
    attempts: int = 0
    duration_s: float = 0.0
    detail: str = ""


@dataclass
class RunReport:
    pipeline: str
    steps: list[StepResult] = field(default_factory=list)
    started_at: float = 0.0
    finished_at: float = 0.0

    @property
    def success(self) -> bool:
        return all(s.status == "success" for s in self.steps)

    @property
    def duration_s(self) -> float:
        return round(self.finished_at - self.started_at, 3)

    def to_dict(self) -> dict:
        return {
            "pipeline": self.pipeline,
            "success": self.success,
            "duration_s": self.duration_s,
            "steps": [asdict(s) for s in self.steps],
        }


def _downstream_of(dag: DAG, failed: set[str]) -> set[str]:
    """Trả về tập task phụ thuộc (gián tiếp) vào bất kỳ task nào trong `failed`."""
    blocked = set(failed)
    changed = True
    while changed:
        changed = False
        for t in dag.tasks.values():
            if t.name in blocked:
                continue
            if any(d in blocked for d in t.deps):
                blocked.add(t.name)
                changed = True
    return blocked - failed


class Runner:
    def __init__(self, dag: DAG, name: str = "dulichviet_capstone_p1") -> None:
        self.dag = dag
        self.name = name

    def run(self, ctx: Context | None = None, report_path: Path | None = None) -> RunReport:
        self.dag.validate()
        ctx = ctx or Context()
        order = self.dag.topological_order()
        report = RunReport(pipeline=self.name, started_at=time.time())

        failed: set[str] = set()
        blocked: set[str] = set()

        for name in order:
            task = self.dag.tasks[name]

            if name in blocked:
                report.steps.append(StepResult(name, "skipped", detail="upstream lỗi"))
                logger.warning("SKIP {} (upstream lỗi)", name)
                continue

            result = self._run_task(task, ctx)
            report.steps.append(result)

            if result.status in ("failed", "gate_failed"):
                failed.add(name)
                blocked = _downstream_of(self.dag, failed)

        report.finished_at = time.time()
        self._write_report(report, report_path)
        return report

    def _run_task(self, task: Task, ctx: Context) -> StepResult:
        start = time.time()
        last_err = ""
        max_attempts = task.retries + 1
        for attempt in range(1, max_attempts + 1):
            try:
                out = task.run(ctx)
                # Gate: kiểm tra .passed
                if task.is_gate and getattr(out, "passed", True) is False:
                    dur = round(time.time() - start, 3)
                    detail = f"gate FAILED ({getattr(out, 'n_hard_failures', '?')} lỗi cứng)"
                    logger.error("GATE {} -> {}", task.name, detail)
                    return StepResult(task.name, "gate_failed", attempt, dur, detail)
                dur = round(time.time() - start, 3)
                logger.success("OK {} ({} lần thử, {}s)", task.name, attempt, dur)
                return StepResult(task.name, "success", attempt, dur)
            except Exception as exc:  # noqa: BLE001
                last_err = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    "Task {} lỗi lần {}/{}: {}", task.name, attempt, max_attempts, last_err
                )
                logger.debug(traceback.format_exc())
        dur = round(time.time() - start, 3)
        logger.error("FAIL {} sau {} lần thử: {}", task.name, max_attempts, last_err)
        return StepResult(task.name, "failed", max_attempts, dur, last_err)

    def _write_report(self, report: RunReport, report_path: Path | None) -> None:
        report_path = report_path or (SETTINGS.reports_dir / "run_report.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Đã ghi run report -> {}", report_path)
