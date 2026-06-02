"""DAG tối giản: Task (id, fn, deps, retries, is_gate) + toposort.

is_gate=True nghĩa là task trả về (ok: bool, ...); nếu ok=False, runner HALT
toàn bộ DAG (mô phỏng quality gate chặn pipeline).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Task:
    id: str
    fn: Callable[[dict], object]
    deps: list[str] = field(default_factory=list)
    retries: int = 0
    is_gate: bool = False


class CycleError(ValueError):
    """DAG có chu trình -> không toposort được."""


def toposort(tasks: list[Task]) -> list[str]:
    """Sắp thứ tự topo (Kahn). Tie-break theo id để KẾT QUẢ ỔN ĐỊNH (test exact)."""
    ids = {t.id for t in tasks}
    for t in tasks:
        for d in t.deps:
            if d not in ids:
                raise ValueError(f"Task {t.id!r} phụ thuộc {d!r} không tồn tại")

    indeg = {t.id: 0 for t in tasks}
    adj: dict[str, list[str]] = {t.id: [] for t in tasks}
    for t in tasks:
        for d in t.deps:
            adj[d].append(t.id)
            indeg[t.id] += 1

    ready = sorted([i for i, v in indeg.items() if v == 0])
    order: list[str] = []
    while ready:
        nid = ready.pop(0)
        order.append(nid)
        for nxt in sorted(adj[nid]):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
        ready.sort()

    if len(order) != len(tasks):
        raise CycleError("DAG có chu trình")
    return order
