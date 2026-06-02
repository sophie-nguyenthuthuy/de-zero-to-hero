"""Router admin: thống kê toàn hệ thống. Chỉ role=admin truy cập được."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin
from app.models.transaction import Transaction
from app.models.user import User
from app.models.wallet import Wallet

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class TopUser(BaseModel):
    """Một user trong bảng xếp hạng theo số dư."""

    user_id: int
    full_name: str
    phone: str
    balance: int


class Analytics(BaseModel):
    """Tổng quan hệ thống."""

    total_users: int
    total_wallets: int
    total_balance: int
    total_transactions: int
    total_transfer_volume: int
    top_users: list[TopUser]


@router.get("/analytics", response_model=Analytics)
def analytics(db: Session = Depends(get_db)) -> Analytics:
    """Số liệu tổng: user, ví, tổng số dư, khối lượng chuyển tiền, top user."""
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    total_wallets = db.scalar(select(func.count()).select_from(Wallet)) or 0
    total_balance = db.scalar(select(func.coalesce(func.sum(Wallet.balance), 0))) or 0
    total_txn = db.scalar(select(func.count()).select_from(Transaction)) or 0
    transfer_volume = (
        db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.txn_type == "TRANSFER"
            )
        )
        or 0
    )

    rows = db.execute(
        select(User.id, User.full_name, User.phone, Wallet.balance)
        .join(Wallet, Wallet.user_id == User.id)
        .order_by(Wallet.balance.desc())
        .limit(5)
    ).all()
    top = [
        TopUser(user_id=r.id, full_name=r.full_name, phone=r.phone, balance=r.balance) for r in rows
    ]

    return Analytics(
        total_users=total_users,
        total_wallets=total_wallets,
        total_balance=total_balance,
        total_transactions=total_txn,
        total_transfer_volume=transfer_volume,
        top_users=top,
    )
