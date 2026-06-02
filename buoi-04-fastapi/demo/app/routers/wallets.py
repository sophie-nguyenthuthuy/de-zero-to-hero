"""Router ví: xem số dư, nạp tiền, sao kê (phân trang + lọc theo loại giao dịch)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.transaction import TXN_TYPES, Transaction
from app.models.user import User
from app.schemas.wallet import StatementOut, TopupIn, TransferResult, WalletOut
from app.services import wallet_service

router = APIRouter(prefix="/wallets", tags=["wallets"])


@router.get("/me", response_model=WalletOut)
def my_wallet(current: User = Depends(get_current_user)) -> WalletOut:
    """Số dư ví của tôi."""
    return current.wallet


@router.post("/topup", response_model=TransferResult)
def topup(
    payload: TopupIn,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransferResult:
    """Nạp tiền vào ví của tôi."""
    txn, balance = wallet_service.topup(db, current, payload.amount)
    return TransferResult(transaction=txn, new_balance=balance)


@router.get("/statement", response_model=StatementOut)
def statement(
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    txn_type: str | None = Query(default=None, description=f"Lọc theo loại: {TXN_TYPES}"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> StatementOut:
    """Sao kê ví của tôi: mọi giao dịch vào/ra, mới nhất trước."""
    wid = current.wallet.id
    cond = or_(Transaction.from_wallet_id == wid, Transaction.to_wallet_id == wid)

    count_q = select(func.count()).select_from(Transaction).where(cond)
    rows_q = select(Transaction).where(cond)
    if txn_type:
        count_q = count_q.where(Transaction.txn_type == txn_type)
        rows_q = rows_q.where(Transaction.txn_type == txn_type)

    total = db.scalar(count_q) or 0
    rows = db.scalars(
        rows_q.order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return StatementOut(total=total, limit=limit, offset=offset, items=list(rows))
