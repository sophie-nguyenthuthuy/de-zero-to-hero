"""Router merchant & thanh toán: liệt kê merchant, thanh toán theo mã merchant."""

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.merchant import Merchant
from app.models.user import User
from app.schemas.wallet import PaymentIn, TransferResult
from app.services import wallet_service

router = APIRouter(tags=["merchants"])


class MerchantOut(BaseModel):
    """Thông tin merchant công khai."""

    model_config = {"from_attributes": True}

    id: int
    name: str
    code: str
    category: str


@router.get("/merchants", response_model=list[MerchantOut])
def list_merchants(db: Session = Depends(get_db)) -> list[Merchant]:
    """Danh sách merchant đang nhận thanh toán."""
    return list(db.scalars(select(Merchant).order_by(Merchant.name)).all())


@router.post("/payments", response_model=TransferResult)
def pay(
    payload: PaymentIn,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TransferResult:
    """Thanh toán cho merchant theo mã. Idempotent qua header Idempotency-Key."""
    txn, balance = wallet_service.pay_merchant(
        db,
        user=current,
        merchant_code=payload.merchant_code,
        amount=payload.amount,
        note=payload.note,
        key=idempotency_key,
    )
    return TransferResult(transaction=txn, new_balance=balance)
