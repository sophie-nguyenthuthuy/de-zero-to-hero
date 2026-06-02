"""Test tính đúng đắn của transformer + xử lý reject/quarantine."""

from __future__ import annotations

from phoviet_etl.config import Settings
from phoviet_etl.transformers import SaleTransformer, TransformResult
from phoviet_etl.transformers.sale_transformer import _daypart, _parse_dt


def test_transform_good_rows(settings: Settings, good_rows: list[dict[str, object]]) -> None:
    tf = SaleTransformer(settings)
    res = TransformResult()
    tf.transform_chunk(good_rows, res)

    assert len(res.clean) == 3
    assert not res.rejected
    s = res.clean[0]
    assert s.gross_amount == 130000
    assert s.net_amount + s.vat_amount == s.gross_amount
    assert s.branch_name == "PhởViệt Quận 1"
    assert s.item_category == "Món chính"
    assert s.daypart == "sáng"


def test_transform_rejects_bad_rows(settings: Settings, bad_rows: list[dict[str, object]]) -> None:
    tf = SaleTransformer(settings)
    res = TransformResult()
    tf.transform_chunk(bad_rows, res)

    assert not res.clean
    assert len(res.rejected) == 2
    reasons = " ".join(r.reason for r in res.rejected)
    assert "chi nhánh" in reasons
    assert "VAT" in reasons


def test_transform_dedupe_across_chunks(
    settings: Settings, good_rows: list[dict[str, object]]
) -> None:
    tf = SaleTransformer(settings)
    res = TransformResult()
    tf.transform_chunk(good_rows[:1], res)
    tf.transform_chunk(good_rows[:1], res)  # gửi lại cùng txn_id

    assert len(res.clean) == 1
    assert len(res.rejected) == 1
    assert "trùng" in res.rejected[0].reason


def test_transform_rejects_bad_datetime(settings: Settings) -> None:
    tf = SaleTransformer(settings)
    res = TransformResult()
    tf.transform_chunk(
        [
            {
                "txn_id": "X1",
                "branch_code": "Q1",
                "item_name": "Phở bò",
                "qty": 1,
                "unit_price": 65000,
                "vat_rate": 10,
                "payment_method": "CASH",
                "sold_at": "không phải ngày",
            }
        ],
        res,
    )
    assert not res.clean
    assert "thời gian" in res.rejected[0].reason


def test_transform_rejects_unknown_item(settings: Settings) -> None:
    tf = SaleTransformer(settings)
    res = TransformResult()
    tf.transform_chunk(
        [
            {
                "txn_id": "X2",
                "branch_code": "Q1",
                "item_name": "Pizza",
                "qty": 1,
                "unit_price": 99000,
                "vat_rate": 10,
                "payment_method": "CASH",
                "sold_at": "2026-05-30 12:00:00",
            }
        ],
        res,
    )
    assert "thực đơn" in res.rejected[0].reason


def test_daypart_buckets() -> None:
    assert _daypart(8) == "sáng"
    assert _daypart(12) == "trưa"
    assert _daypart(16) == "chiều"
    assert _daypart(21) == "tối"


def test_parse_dt_multiple_formats() -> None:
    assert _parse_dt("2026-05-30 08:30:00") is not None
    assert _parse_dt("30/05/2026 08:30") is not None
    assert _parse_dt("rác") is None
