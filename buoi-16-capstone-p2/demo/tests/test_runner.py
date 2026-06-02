"""Test orchestrator: thứ tự toposort, retries, và GATE halt."""

from __future__ import annotations

import pytest

from dulichviet.orchestration.dag import CycleError, Task, toposort
from dulichviet.orchestration.runner import RunReport, run_dag


def test_toposort_order_stable():
    tasks = [
        Task("d", lambda c: None, deps=["b", "c"]),
        Task("b", lambda c: None, deps=["a"]),
        Task("c", lambda c: None, deps=["a"]),
        Task("a", lambda c: None),
    ]
    assert toposort(tasks) == ["a", "b", "c", "d"]


def test_toposort_detects_cycle():
    tasks = [
        Task("x", lambda c: None, deps=["y"]),
        Task("y", lambda c: None, deps=["x"]),
    ]
    with pytest.raises(CycleError):
        toposort(tasks)


def test_runner_executes_in_order():
    log: list[str] = []
    tasks = [
        Task("a", lambda c: log.append("a")),
        Task("b", lambda c: log.append("b"), deps=["a"]),
        Task("c", lambda c: log.append("c"), deps=["b"]),
    ]
    rep = run_dag(tasks)
    assert isinstance(rep, RunReport)
    assert rep.executed == ["a", "b", "c"]
    assert log == ["a", "b", "c"]
    assert not rep.halted


def test_gate_halt_skips_downstream():
    log: list[str] = []

    def gate_fail(c):
        log.append("gate")
        return {"passed": False}

    tasks = [
        Task("a", lambda c: log.append("a")),
        Task("gate", gate_fail, deps=["a"], is_gate=True),
        Task("b", lambda c: log.append("b"), deps=["gate"]),
    ]
    rep = run_dag(tasks)
    assert rep.halted
    assert rep.halted_at == "gate"
    assert "b" in rep.skipped
    assert "b" not in log  # downstream KHÔNG chạy


def test_retries_then_success():
    state = {"n": 0}

    def flaky(c):
        state["n"] += 1
        if state["n"] < 2:
            raise RuntimeError("tạm lỗi")
        return {"ok": True}

    tasks = [Task("flaky", flaky, retries=2)]
    rep = run_dag(tasks)
    assert not rep.halted
    assert rep.attempts["flaky"] == 2


def test_retries_exhausted_halts():
    def always_fail(c):
        raise RuntimeError("hỏng")

    tasks = [Task("bad", always_fail, retries=1)]
    rep = run_dag(tasks)
    assert rep.halted
    assert rep.halted_at == "bad"
    assert rep.attempts["bad"] == 2


def test_full_capstone_run_all(built_warehouse):
    # built_warehouse đảm bảo isolated_data + reload; chạy DAG đầy đủ.
    config, _ = built_warehouse
    from dulichviet.orchestration import runner

    rep = runner.run_all(n_bookings=600, n_events=300)
    assert not rep.halted
    assert rep.order == [
        "gen",
        "bronze",
        "silver",
        "dq_batch",
        "gold",
        "dq_gold",
        "stream",
        "publish_serving",
    ]
    assert rep.executed[-1] == "publish_serving"
    assert config.LINEAGE_PATH.exists()
    assert (config.STREAM_DIR / "live_kpi.json").exists()
