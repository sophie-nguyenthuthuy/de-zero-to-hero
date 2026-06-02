"""Test các validator của pydantic model."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from phoviet_etl.models import CleanSale, PosTransaction


def _make_clean(**over: object) -> CleanSale:
    base: dict[str, object] = {
        "txn_id": "T1",
        "branch_code": "Q1",
        "branch_name": "PhởViệt Quận 1",
        "item_name": "Phở bò",
        "item_category": "Món chính",
        "qty": 2,
        "unit_price": 65000,
        "gross_amount": 130000,
        "vat_rate": 10,
        "vat_amount": 11818,
        "net_amount": 118182,
        "payment_method": "CASH",
        "sold_at": datetime(2026, 5, 30, 8, 30),
        "sale_date": "2026-05-30",
        "hour": 8,
        "daypart": "sáng",
    }
    base.update(over)
    return CleanSale(**base)  # type: ignore[arg-type]


def test_pos_transaction_strips_whitespace() -> None:
    txn = PosTransaction(
        txn_id=" T1 ",
        branch_code="Q1",
        item_name=" Phở bò ",
        qty=1,
        unit_price=65000,
        vat_rate=10,
        payment_method="CASH",
        sold_at="2026-05-30 08:30:00",
    )
    assert txn.txn_id == "T1"
    assert txn.item_name == "Phở bò"


def test_clean_sale_valid() -> None:
    sale = _make_clean()
    assert sale.net_amount + sale.vat_amount == sale.gross_amount


def test_clean_sale_rejects_unknown_payment() -> None:
    with pytest.raises(ValidationError, match="thanh toán"):
        _make_clean(payment_method="BITCOIN")


def test_clean_sale_rejects_unknown_branch() -> None:
    with pytest.raises(ValidationError, match="chi nhánh"):
        _make_clean(branch_code="ZZ")


def test_clean_sale_rejects_bad_category() -> None:
    with pytest.raises(ValidationError, match="Nhóm món"):
        _make_clean(item_category="Lạ")


def test_clean_sale_rejects_money_mismatch() -> None:
    with pytest.raises(ValidationError, match="gross"):
        _make_clean(gross_amount=999999)


def test_clean_sale_rejects_net_vat_mismatch() -> None:
    with pytest.raises(ValidationError, match="net"):
        _make_clean(vat_amount=0)


def test_clean_sale_rejects_nonpositive_qty() -> None:
    with pytest.raises(ValidationError):
        _make_clean(qty=0)
