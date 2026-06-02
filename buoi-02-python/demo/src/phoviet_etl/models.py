"""Các model pydantic v2 cho ETL PhởViệt.

- :class:`PosTransaction`: bản ghi RAW đọc trực tiếp từ file POS (lỏng lẻo).
- :class:`CleanSale`: bản ghi đã VALIDATE & ENRICH (chặt chẽ, sẵn sàng load).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .config import KNOWN_BRANCHES, KNOWN_PAYMENTS, MENU_CATEGORY


class PosTransaction(BaseModel):
    """Bản ghi POS thô. Chấp nhận kiểu lỏng để bắt lỗi ở transformer."""

    model_config = ConfigDict(str_strip_whitespace=True)

    txn_id: str
    branch_code: str
    item_name: str
    qty: int
    unit_price: int
    vat_rate: int
    payment_method: str
    sold_at: str  # chuỗi thời gian thô, parse ở transformer


class CleanSale(BaseModel):
    """Bản ghi bán hàng đã làm sạch, validate và làm giàu."""

    model_config = ConfigDict(str_strip_whitespace=True)

    txn_id: str
    branch_code: str
    branch_name: str
    item_name: str
    item_category: str
    qty: int = Field(gt=0)
    unit_price: int = Field(gt=0)
    gross_amount: int = Field(gt=0)  # qty * unit_price
    vat_rate: int
    vat_amount: int = Field(ge=0)
    net_amount: int = Field(gt=0)  # gross - vat
    payment_method: str
    sold_at: datetime
    sale_date: str  # YYYY-MM-DD, dùng phân vùng
    hour: int = Field(ge=0, le=23)
    daypart: str  # sáng / trưa / chiều / tối

    @field_validator("payment_method")
    @classmethod
    def _known_payment(cls, v: str) -> str:
        v = v.upper()
        if v not in KNOWN_PAYMENTS:
            raise ValueError(f"Phương thức thanh toán không hợp lệ: {v!r}")
        return v

    @field_validator("branch_code")
    @classmethod
    def _known_branch(cls, v: str) -> str:
        if v not in KNOWN_BRANCHES:
            raise ValueError(f"Mã chi nhánh không hợp lệ: {v!r}")
        return v

    @field_validator("item_category")
    @classmethod
    def _known_category(cls, v: str) -> str:
        if v not in set(MENU_CATEGORY.values()):
            raise ValueError(f"Nhóm món không hợp lệ: {v!r}")
        return v

    @model_validator(mode="after")
    def _check_money(self) -> CleanSale:
        if self.gross_amount != self.qty * self.unit_price:
            raise ValueError("gross_amount != qty * unit_price")
        if self.net_amount + self.vat_amount != self.gross_amount:
            raise ValueError("net + vat != gross")
        return self
