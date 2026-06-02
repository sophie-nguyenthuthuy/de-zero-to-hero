"""Router chuyển tiền: hỗ trợ header Idempotency-Key, atomic, chống số dư âm."""

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.wallet import TransferIn, TransferResult
from app.services import wallet_service

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.post("", response_model=TransferResult)
def create_transfer(
    payload: TransferIn,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TransferResult:
    """Chuyển tiền tới SĐT người nhận.

    - Gửi lại cùng `Idempotency-Key` -> trả đúng giao dịch cũ (không trừ tiền 2 lần).
    - Số dư không đủ -> 400. Chuyển cho chính mình -> 400.
    """
    txn, balance = wallet_service.transfer(
        db,
        sender=current,
        to_phone=payload.to_phone,
        amount=payload.amount,
        note=payload.note,
        key=idempotency_key,
    )
    return TransferResult(transaction=txn, new_balance=balance)
