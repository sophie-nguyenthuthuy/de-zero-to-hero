"""Test orchestrator: thứ tự topo, retry, và DQ gate chặn downstream."""

from __future__ import annotations

import pytest

from dulichviet.orchestration.dag import DAG, Context, Task
from dulichviet.orchestration.runner import Runner


def test_topological_order_respects_deps():
    dag = DAG()
    order_log = []
    mk = lambda n: lambda ctx: order_log.append(n)  # noqa: E731
    dag.add(Task("a", mk("a")))
    dag.add(Task("b", mk("b"), deps=["a"]))
    dag.add(Task("c", mk("c"), deps=["b"]))
    dag.add(Task("d", mk("d"), deps=["a"]))
    Runner(dag).run(Context())
    # a trước b,d ; b trước c
    assert order_log.index("a") < order_log.index("b")
    assert order_log.index("a") < order_log.index("d")
    assert order_log.index("b") < order_log.index("c")


def test_cycle_detected():
    dag = DAG()
    dag.add(Task("a", lambda c: None, deps=["b"]))
    dag.add(Task("b", lambda c: None, deps=["a"]))
    with pytest.raises(ValueError):
        dag.validate()


def test_retry_then_success():
    state = {"n": 0}

    def flaky(ctx):
        state["n"] += 1
        if state["n"] < 3:
            raise RuntimeError("tạm lỗi")
        return "ok"

    dag = DAG()
    dag.add(Task("flaky", flaky, retries=3))
    report = Runner(dag).run(Context())
    step = report.steps[0]
    assert step.status == "success"
    assert step.attempts == 3


def test_failure_blocks_downstream():
    ran = []
    dag = DAG()
    dag.add(Task("up", lambda c: (_ for _ in ()).throw(RuntimeError("boom")), retries=0))
    dag.add(Task("mid", lambda c: ran.append("mid"), deps=["up"]))
    dag.add(Task("down", lambda c: ran.append("down"), deps=["mid"]))
    report = Runner(dag).run(Context())
    status = {s.name: s.status for s in report.steps}
    assert status["up"] == "failed"
    assert status["mid"] == "skipped"
    assert status["down"] == "skipped"
    assert ran == []  # không task downstream nào chạy


def test_dq_gate_halts_pipeline():
    """Gate trả về object .passed=False -> downstream bị skip."""

    class Gate:
        passed = False
        n_hard_failures = 2

    ran = []
    dag = DAG()
    dag.add(Task("silver", lambda c: ran.append("silver")))
    dag.add(Task("dq", lambda c: Gate(), deps=["silver"], is_gate=True))
    dag.add(Task("gold", lambda c: ran.append("gold"), deps=["dq"]))
    report = Runner(dag).run(Context())
    status = {s.name: s.status for s in report.steps}
    assert status["silver"] == "success"
    assert status["dq"] == "gate_failed"
    assert status["gold"] == "skipped"
    assert "gold" not in ran


def test_full_pipeline_runs_green(tmp_path, monkeypatch):
    """Pipeline thật chạy xanh end-to-end trên thư mục tạm."""
    monkeypatch.setenv("DLV_DATA_DIR", str(tmp_path / "data"))
    from dulichviet.orchestration.pipeline import build_pipeline

    report = Runner(build_pipeline()).run(Context())
    assert report.success is True
    statuses = [s.status for s in report.steps]
    assert statuses == ["success"] * 5
    # gold artifacts tồn tại
    assert (tmp_path / "data" / "gold" / "aov.parquet").exists()
