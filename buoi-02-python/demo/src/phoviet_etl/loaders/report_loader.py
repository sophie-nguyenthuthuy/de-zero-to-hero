"""ReportLoader — sinh báo cáo tổng hợp ngày (JSON + bảng rich)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from loguru import logger
from rich.console import Console
from rich.table import Table

from ..models import CleanSale
from ..result import LoadError


def build_summary(
    sales: list[CleanSale],
    *,
    rows_in: int,
    rows_rejected: int,
) -> dict[str, Any]:
    """Tổng hợp số liệu báo cáo từ danh sách bản ghi sạch."""
    by_branch: dict[str, dict[str, int]] = defaultdict(
        lambda: {"rows": 0, "qty": 0, "net": 0, "vat": 0, "gross": 0}
    )
    by_payment: dict[str, int] = defaultdict(int)
    for s in sales:
        b = by_branch[s.branch_name]
        b["rows"] += 1
        b["qty"] += s.qty
        b["net"] += s.net_amount
        b["vat"] += s.vat_amount
        b["gross"] += s.gross_amount
        by_payment[s.payment_method] += s.gross_amount

    total_gross = sum(s.gross_amount for s in sales)
    total_net = sum(s.net_amount for s in sales)
    total_vat = sum(s.vat_amount for s in sales)

    return {
        "rows_in": rows_in,
        "rows_out": len(sales),
        "rows_rejected": rows_rejected,
        "total_gross_vnd": total_gross,
        "total_net_vnd": total_net,
        "total_vat_vnd": total_vat,
        "by_branch": {k: dict(v) for k, v in sorted(by_branch.items())},
        "by_payment_gross_vnd": dict(sorted(by_payment.items())),
    }


class ReportLoader:
    """Ghi report JSON ra đĩa và in bảng tổng hợp ra console bằng rich."""

    def __init__(self, output_dir: Path, console: Console | None = None) -> None:
        self.output_dir = output_dir
        self.console = console or Console()

    def write_json(self, summary: dict[str, Any], *, dry_run: bool = False) -> Path:
        path = self.output_dir / "summary.json"
        if dry_run:
            logger.info("[dry-run] Bỏ qua ghi report JSON")
            return path
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            raise LoadError(f"Ghi report JSON thất bại: {exc}") from exc
        logger.success("Đã ghi report -> {}", path)
        return path

    def render_console(self, summary: dict[str, Any]) -> None:
        """In bảng tổng hợp đẹp mắt ra terminal."""
        table = Table(title="PhởViệt — Tổng hợp doanh thu theo chi nhánh")
        table.add_column("Chi nhánh", style="cyan", no_wrap=True)
        table.add_column("Số HĐ", justify="right")
        table.add_column("SL món", justify="right")
        table.add_column("Doanh thu (VND)", justify="right", style="green")
        table.add_column("VAT (VND)", justify="right", style="yellow")

        for branch, m in summary["by_branch"].items():
            table.add_row(
                branch,
                f"{m['rows']:,}",
                f"{m['qty']:,}",
                f"{m['gross']:,}",
                f"{m['vat']:,}",
            )
        table.add_section()
        table.add_row(
            "[bold]TỔNG[/bold]",
            f"{summary['rows_out']:,}",
            "",
            f"[bold]{summary['total_gross_vnd']:,}[/bold]",
            f"[bold]{summary['total_vat_vnd']:,}[/bold]",
        )
        self.console.print(table)
        self.console.print(
            f"Dòng vào: [bold]{summary['rows_in']:,}[/bold] | "
            f"Sạch: [green]{summary['rows_out']:,}[/green] | "
            f"Bị loại: [red]{summary['rows_rejected']:,}[/red]"
        )
