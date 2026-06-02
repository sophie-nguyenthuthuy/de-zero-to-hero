"""Khai báo DAG: các bước (Task) + phụ thuộc giữa chúng.

Một Task tối giản gồm: tên, hàm chạy, danh sách phụ thuộc (upstream), số lần
retry. Runner sẽ topological-sort rồi chạy. Một số task là "gate" — nếu fail
thì toàn bộ downstream bị skip (đây là điểm cốt lõi của DQ gate).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Task:
    name: str
    run: Callable[[Context], object]
    deps: list[str] = field(default_factory=list)
    retries: int = 0
    # Nếu là gate và task trả về một đối tượng có thuộc tính .passed == False,
    # runner sẽ coi như "gate failed" và chặn downstream (không phải exception).
    is_gate: bool = False


@dataclass
class Context:
    """Trạng thái chia sẻ giữa các task trong một lần chạy."""

    artifacts: dict[str, object] = field(default_factory=dict)

    def set(self, key: str, value: object) -> None:
        self.artifacts[key] = value

    def get(self, key: str, default: object = None) -> object:
        return self.artifacts.get(key, default)


class DAG:
    """Đồ thị task có hướng, không chu trình."""

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}

    def add(self, task: Task) -> DAG:
        if task.name in self._tasks:
            raise ValueError(f"Task trùng tên: {task.name}")
        self._tasks[task.name] = task
        return self

    @property
    def tasks(self) -> dict[str, Task]:
        return self._tasks

    def validate(self) -> None:
        """Kiểm tra dep tồn tại + không có chu trình."""
        for t in self._tasks.values():
            for d in t.deps:
                if d not in self._tasks:
                    raise ValueError(f"Task {t.name} phụ thuộc task không tồn tại: {d}")
        self.topological_order()  # ném lỗi nếu có chu trình

    def topological_order(self) -> list[str]:
        """Kahn's algorithm. Ổn định (deterministic) nhờ sắp xếp tên."""
        indeg: dict[str, int] = {n: 0 for n in self._tasks}
        for t in self._tasks.values():
            for _ in t.deps:
                indeg[t.name] += 1
        ready = deque(sorted(n for n, d in indeg.items() if d == 0))
        order: list[str] = []
        while ready:
            n = ready.popleft()
            order.append(n)
            # cập nhật các task phụ thuộc n
            for cand in self._tasks.values():
                if n in cand.deps:
                    indeg[cand.name] -= 1
                    if indeg[cand.name] == 0:
                        # chèn giữ thứ tự tên cho deterministic
                        ready.append(cand.name)
                        _resort(ready)
        if len(order) != len(self._tasks):
            raise ValueError("DAG có chu trình — không topological-sort được")
        return order


def _resort(dq: deque) -> None:
    items = sorted(dq)
    dq.clear()
    dq.extend(items)
