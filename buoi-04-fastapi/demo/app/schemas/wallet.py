"""Schema ví & giao dịch: balance, chuyển tiền, nạp, thanh toán, sao kê."""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class WalletOut(BaseModel):
    """Thông tin ví trả về (balance theo VND đồng)."""

    model_config = {"from_attributes": True}

    id: int
    user_id: int
    balance: int
    currency: str


class TransferIn(BaseModel):
    """Yêu cầu chuyển tiền giữa hai ví (qua SĐT người nhận)."""

    to_phone: str = Field(examples=["0907654321"])
    amount: int = Field(gt=0, examples=[50000], description="Số tiền VND, phải > 0")
    note: str | None = Field(default=None, max_length=255)


class TopupIn(BaseModel):
    """Nạp tiền vào ví của chính mình (mô phỏng nạp từ ngân hàng)."""

    amount: int = Field(gt=0, examples=[100000])


class PaymentIn(BaseModel):
    """Thanh toán cho merchant theo mã merchant."""

    merchant_code: str = Field(examples=["VINMART"])
    amount: int = Field(gt=0, examples=[35000])
    note: str | None = Field(default=None, max_length=255)


class TransactionOut(BaseModel):
    """Một dòng sao kê."""

    model_config = {"from_attributes": True}

    id: int
    txn_type: str
    amount: int
    from_wallet_id: int | None
    to_wallet_id: int | None
    merchant_id: int | None
    note: str | None
    status: str
    created_at: datetime


class StatementOut(BaseModel):
    """Kết quả sao kê có phân trang."""

    total: int
    limit: int
    offset: int
    items: list[TransactionOut]


class TransferResult(BaseModel):
    """Kết quả chuyển/nạp/thanh toán: giao dịch + số dư mới."""

    transaction: TransactionOut
    new_balance: int


class _SelfTransferMixin(BaseModel):
    """Không dùng trực tiếp; minh hoạ validator self-transfer ở router."""

    @model_validator(mode="after")
    def _noop(self):
        return self
