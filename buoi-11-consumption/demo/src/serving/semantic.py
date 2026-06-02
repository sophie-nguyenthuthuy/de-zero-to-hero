"""Semantic layer tối giản.

Ý tưởng: định nghĩa MỘT chỗ duy nhất cho mỗi metric (revenue, aov, basket_size...)
dưới dạng biểu thức SQL trên fact table. API, dashboard và test cùng tham chiếu
định nghĩa này -> tránh "mỗi nơi tính một kiểu".

Một metric = (tên, mô tả, biểu thức SQL aggregate). Muốn đo theo chiều nào
(ngày, cửa hàng, ngành hàng...) thì ghép với GROUP BY tương ứng.

Đây là phiên bản "đồ chơi" của các semantic layer thật (dbt MetricFlow, Cube, LookML):
metric định nghĩa 1 lần, tái sử dụng ở nhiều nơi.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Metric:
    name: str
    label: str  # nhãn tiếng Việt cho dashboard
    description: str
    sql: str  # biểu thức aggregate trên fact f (alias = f)


# Fact "ngữ nghĩa": mỗi dòng fact_sales là 1 line item.
# Một "đơn" (order) = nhiều line items chung order_id.
METRICS: dict[str, Metric] = {
    "revenue": Metric(
        name="revenue",
        label="Doanh thu (VND)",
        description="Tổng tiền hàng = SUM(line_amount).",
        sql="SUM(f.line_amount)",
    ),
    "orders": Metric(
        name="orders",
        label="Số đơn",
        description="Số đơn duy nhất = COUNT(DISTINCT order_id).",
        sql="COUNT(DISTINCT f.order_id)",
    ),
    "units": Metric(
        name="units",
        label="Số sản phẩm bán ra",
        description="Tổng số lượng = SUM(quantity).",
        sql="SUM(f.quantity)",
    ),
    "aov": Metric(
        name="aov",
        label="Giá trị đơn trung bình (AOV)",
        description="Average Order Value = doanh thu / số đơn.",
        sql="SUM(f.line_amount) * 1.0 / COUNT(DISTINCT f.order_id)",
    ),
    "basket_size": Metric(
        name="basket_size",
        label="Số mặt hàng / đơn",
        description="Basket size = số line items / số đơn.",
        sql="COUNT(*) * 1.0 / COUNT(DISTINCT f.order_id)",
    ),
}


def get_metric(name: str) -> Metric:
    if name not in METRICS:
        raise KeyError(f"Metric '{name}' không tồn tại. Có sẵn: {', '.join(METRICS)}")
    return METRICS[name]


def metric_expr(name: str) -> str:
    """Trả về biểu thức SQL của metric kèm alias = tên metric."""
    m = get_metric(name)
    return f"{m.sql} AS {m.name}"


def build_query(
    metrics: list[str],
    fact_table: str = "fact_sales",
    dimensions: list[str] | None = None,
    where: str | None = None,
    order_by: str | None = None,
    limit: int | None = None,
) -> str:
    """Sinh câu SQL từ danh sách metric + dimension.

    dimensions: danh sách cột (đã join sẵn vào view) dùng cho SELECT + GROUP BY.
    Trả về 1 chuỗi SQL chạy được trên DuckDB/ClickHouse với view có alias f.
    """
    dimensions = dimensions or []
    select_parts = list(dimensions) + [metric_expr(m) for m in metrics]
    sql = "SELECT " + ", ".join(select_parts)
    sql += f"\nFROM {fact_table} AS f"
    if where:
        sql += f"\nWHERE {where}"
    if dimensions:
        sql += "\nGROUP BY " + ", ".join(dimensions)
    if order_by:
        sql += f"\nORDER BY {order_by}"
    if limit is not None:
        sql += f"\nLIMIT {limit}"
    return sql


def list_metrics() -> list[dict[str, str]]:
    """Liệt kê metric cho API /metrics (phục vụ khám phá semantic layer)."""
    return [
        {"name": m.name, "label": m.label, "description": m.description, "sql": m.sql}
        for m in METRICS.values()
    ]
