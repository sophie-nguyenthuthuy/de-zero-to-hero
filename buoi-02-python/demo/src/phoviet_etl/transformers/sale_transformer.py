"""SaleTransformer — pipeline 8 bước biến đổi bản ghi POS thô thành CleanSale.

Các bước:
  1. Dedupe       — loại bản ghi trùng ``txn_id``.
  2. Validate     — ép kiểu sang :class:`PosTransaction` (bắt lỗi kiểu/thiếu cột).
  3. Parse datetime — đọc nhiều định dạng thời gian thành ``datetime``.
  4. Derive       — suy ra ``hour`` và ``daypart`` (sáng/trưa/chiều/tối).
  5. Compute      — tính gross, vat, net theo thuế suất.
  6. Branch normalize — chuẩn hoá mã & gắn tên chi nhánh.
  7. Currency cast — ép tiền về int VND (không có số lẻ).
  8. Enrich menu  — gắn nhóm món (item_category) cho từng món.

Bản ghi không qua được bước nào sẽ bị CÁCH LY (quarantine) kèm lý do,
thay vì làm sập cả pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from loguru import logger
from pydantic import ValidationError as PydanticValidationError

from ..config import KNOWN_BRANCHES, MENU_CATEGORY, Settings
from ..models import CleanSale, PosTransaction
from ..result import RejectedRow, Result

# Các định dạng thời gian POS có thể gặp.
_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%Y-%m-%d %H:%M",
)


@dataclass
class TransformResult:
    """Kết quả transform một lô dữ liệu."""

    clean: list[CleanSale] = field(default_factory=list)
    rejected: list[RejectedRow] = field(default_factory=list)
    seen_ids: set[str] = field(default_factory=set)


def _daypart(hour: int) -> str:
    if 5 <= hour < 11:
        return "sáng"
    if 11 <= hour < 14:
        return "trưa"
    if 14 <= hour < 18:
        return "chiều"
    return "tối"


def _parse_dt(raw: str) -> datetime | None:
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


class SaleTransformer:
    """Biến đổi list bản ghi thô thành :class:`CleanSale` đã kiểm định."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def transform_chunk(self, rows: list[dict[str, object]], result: TransformResult) -> None:
        """Transform 1 chunk, cập nhật ``result`` tại chỗ (đã dedupe xuyên chunk)."""
        for raw in rows:
            outcome = self._transform_one(raw, result.seen_ids)
            if outcome.is_ok:
                result.clean.append(outcome.unwrap())
            else:
                result.rejected.append(
                    RejectedRow(reason=outcome.error or "không rõ", raw=dict(raw))
                )

    def _transform_one(self, raw: dict[str, object], seen_ids: set[str]) -> Result[CleanSale]:
        # --- Bước 1: Dedupe ---
        txn_id = str(raw.get("txn_id", "")).strip()
        if not txn_id:
            return Result.fail("thiếu txn_id")
        if txn_id in seen_ids:
            return Result.fail(f"trùng txn_id={txn_id}")

        # --- Bước 2: Validate kiểu thô ---
        try:
            txn = PosTransaction.model_validate(raw)
        except PydanticValidationError as exc:
            msg = exc.errors()[0]["msg"] if exc.errors() else "validate thất bại"
            return Result.fail(f"sai kiểu: {msg}")

        if txn.qty <= 0 or txn.unit_price <= 0:
            return Result.fail("qty/unit_price phải dương")

        # --- Bước 3: Parse datetime ---
        sold_at = _parse_dt(txn.sold_at)
        if sold_at is None:
            return Result.fail(f"thời gian không parse được: {txn.sold_at!r}")

        # --- Bước 4: Derive hour/daypart ---
        hour = sold_at.hour
        daypart = _daypart(hour)

        # --- Bước 5: Compute gross/vat/net ---
        if txn.vat_rate not in self.settings.valid_vat_rates:
            return Result.fail(f"VAT không hợp lệ: {txn.vat_rate}%")
        gross = txn.qty * txn.unit_price
        vat_amount = round(gross * txn.vat_rate / (100 + txn.vat_rate))
        net_amount = gross - vat_amount

        # --- Bước 6: Branch normalize ---
        branch_code = txn.branch_code.upper()
        branch_name = KNOWN_BRANCHES.get(branch_code)
        if branch_name is None:
            return Result.fail(f"chi nhánh không hợp lệ: {branch_code}")

        # --- Bước 7: Currency cast (VND int) đã đảm bảo qua int ở trên ---
        # --- Bước 8: Enrich menu category ---
        category = MENU_CATEGORY.get(txn.item_name)
        if category is None:
            return Result.fail(f"món không có trong thực đơn: {txn.item_name!r}")

        try:
            sale = CleanSale(
                txn_id=txn_id,
                branch_code=branch_code,
                branch_name=branch_name,
                item_name=txn.item_name,
                item_category=category,
                qty=txn.qty,
                unit_price=txn.unit_price,
                gross_amount=gross,
                vat_rate=txn.vat_rate,
                vat_amount=vat_amount,
                net_amount=net_amount,
                payment_method=txn.payment_method,
                sold_at=sold_at,
                sale_date=sold_at.strftime("%Y-%m-%d"),
                hour=hour,
                daypart=daypart,
            )
        except PydanticValidationError as exc:
            msg = exc.errors()[0]["msg"] if exc.errors() else "CleanSale không hợp lệ"
            return Result.fail(f"clean invalid: {msg}")

        seen_ids.add(txn_id)
        logger.trace("Clean OK txn_id={}", txn_id)
        return Result.ok(sale)
