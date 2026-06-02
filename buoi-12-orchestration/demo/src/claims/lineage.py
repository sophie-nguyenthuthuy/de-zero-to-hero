"""Thin OpenLineage emit helpers.

Mục tiêu: phát sự kiện lineage (START/COMPLETE/FAIL) cho từng task tới Marquez.
Triết lý: NO-OP an toàn khi không có server/SDK — pipeline vẫn chạy bình thường.

  - Nếu OPENLINEAGE_URL rỗng  -> chỉ log ra stdout (dev/local).
  - Nếu có URL nhưng thiếu lib -> bắt ImportError, fallback log.
  - Nếu đủ -> gửi RunEvent thật qua openlineage-python.

Dùng dạng context manager:

    with lineage_run("validate", inputs=["claims_raw"], outputs=["claims_valid"]):
        ... logic task ...
"""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import OPENLINEAGE_NAMESPACE, OPENLINEAGE_URL


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _make_client():
    """Tạo OpenLineageClient nếu có URL + lib; ngược lại trả None (no-op)."""
    if not OPENLINEAGE_URL:
        return None
    try:  # pragma: no cover - phụ thuộc môi trường có SDK + server
        from openlineage.client import OpenLineageClient

        return OpenLineageClient(url=OPENLINEAGE_URL)
    except Exception as exc:  # noqa: BLE001 - cố tình nuốt lỗi để no-op
        print(f"[lineage] không khởi tạo được client ({exc}); chạy no-op.")
        return None


def _emit(client, event_type: str, job_name: str, run_id: str,
          inputs: list[str], outputs: list[str]) -> None:
    if client is None:
        print(f"[lineage:noop] {event_type:8s} job={job_name} "
              f"in={inputs} out={outputs}")
        return
    try:  # pragma: no cover
        from openlineage.client.event_v2 import (
            Dataset,
            Job,
            Run,
            RunEvent,
            RunState,
        )

        event = RunEvent(
            eventType=RunState[event_type],
            eventTime=_now(),
            run=Run(runId=run_id),
            job=Job(namespace=OPENLINEAGE_NAMESPACE, name=job_name),
            inputs=[Dataset(OPENLINEAGE_NAMESPACE, n) for n in inputs],
            outputs=[Dataset(OPENLINEAGE_NAMESPACE, n) for n in outputs],
            producer="baohieman/claims_pipeline",
        )
        client.emit(event)
    except Exception as exc:  # noqa: BLE001
        print(f"[lineage] emit lỗi ({exc}); bỏ qua.")


@contextmanager
def lineage_run(job_name: str, inputs: list[str] | None = None,
                outputs: list[str] | None = None):
    """Context manager phát START -> (COMPLETE | FAIL) quanh logic 1 task."""
    inputs = inputs or []
    outputs = outputs or []
    client = _make_client()
    run_id = str(uuid.uuid4())
    _emit(client, "START", job_name, run_id, inputs, outputs)
    try:
        yield run_id
    except Exception:
        _emit(client, "FAIL", job_name, run_id, inputs, outputs)
        raise
    else:
        _emit(client, "COMPLETE", job_name, run_id, inputs, outputs)
