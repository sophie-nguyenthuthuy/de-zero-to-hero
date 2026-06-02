"""Bắt lineage đơn giản: nodes (dataset/process) + edges (luồng), xuất lineage.json + ASCII.

Mục tiêu giáo dục: cho học viên thấy "data lineage" không cần công cụ nặng —
chỉ là một đồ thị có hướng được bồi đắp khi pipeline chạy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from dulichviet import config


@dataclass
class Lineage:
    nodes: dict[str, dict] = field(default_factory=dict)
    edges: list[tuple[str, str]] = field(default_factory=list)

    def add_node(self, node_id: str, kind: str, layer: str) -> None:
        """kind: 'dataset' | 'process'; layer: 'raw|bronze|silver|gold|stream|serving|dq'."""
        self.nodes[node_id] = {"id": node_id, "kind": kind, "layer": layer}

    def add_edge(self, src: str, dst: str) -> None:
        for n in (src, dst):
            if n not in self.nodes:
                self.add_node(n, "dataset", "unknown")
        if (src, dst) not in self.edges:
            self.edges.append((src, dst))

    def to_dict(self) -> dict:
        return {
            "nodes": list(self.nodes.values()),
            "edges": [{"from": s, "to": d} for s, d in self.edges],
        }

    def save(self, path=None) -> str:
        path = path or config.LINEAGE_PATH
        config.ensure_dirs()
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return str(path)

    def ascii(self) -> str:
        lines = ["Lineage (DuLịchViệt capstone):"]
        for s, d in self.edges:
            lines.append(f"  {s}  ->  {d}")
        return "\n".join(lines)


def default_lineage() -> Lineage:
    """Lineage chuẩn của capstone, phản ánh DAG batch + stream + serving."""
    lg = Lineage()
    # nodes
    lg.add_node("raw.bookings", "dataset", "raw")
    lg.add_node("raw.payments", "dataset", "raw")
    lg.add_node("raw.destinations", "dataset", "raw")
    lg.add_node("proc.bronze", "process", "bronze")
    lg.add_node("bronze.bookings", "dataset", "bronze")
    lg.add_node("proc.silver", "process", "silver")
    lg.add_node("silver.bookings", "dataset", "silver")
    lg.add_node("proc.dq_batch", "process", "dq")
    lg.add_node("proc.gold", "process", "gold")
    lg.add_node("gold.mart_destination", "dataset", "gold")
    lg.add_node("gold.mart_daily_revenue", "dataset", "gold")
    lg.add_node("gold.mart_channel", "dataset", "gold")
    lg.add_node("stream.events", "dataset", "stream")
    lg.add_node("proc.stream", "process", "stream")
    lg.add_node("live.kpi", "dataset", "stream")
    lg.add_node("proc.serving", "process", "serving")
    lg.add_node("serving.api", "dataset", "serving")

    # edges
    for raw in ("raw.bookings", "raw.payments", "raw.destinations"):
        lg.add_edge(raw, "proc.bronze")
    lg.add_edge("proc.bronze", "bronze.bookings")
    lg.add_edge("bronze.bookings", "proc.silver")
    lg.add_edge("proc.silver", "silver.bookings")
    lg.add_edge("silver.bookings", "proc.dq_batch")
    lg.add_edge("silver.bookings", "proc.gold")
    for mart in ("gold.mart_destination", "gold.mart_daily_revenue", "gold.mart_channel"):
        lg.add_edge("proc.gold", mart)
        lg.add_edge(mart, "proc.serving")
    lg.add_edge("stream.events", "proc.stream")
    lg.add_edge("proc.stream", "live.kpi")
    lg.add_edge("live.kpi", "proc.serving")
    lg.add_edge("proc.serving", "serving.api")
    return lg


if __name__ == "__main__":
    lg = default_lineage()
    print(lg.ascii())
    print("Đã lưu:", lg.save())
