"""Logic nghiệp vụ ví: nạp, chuyển, thanh toán — nguyên tử (atomic) và idempotent.

Điểm cốt lõi:
- Khoá hàng (row lock) bằng SELECT ... FOR UPDATE trên PostgreSQL để chống double-spend
  khi hai request chạy song song. SQLite không hỗ trợ FOR UPDATE nên ta bỏ qua an toàn
  (SQLite ghi tuần tự nên không bị tranh chấp trong test).
- Idempotency-Key: nếu key đã xử lý, trả lại đúng giao dịch cũ thay vì làm lại.
- Mọi thay đổi nằm trong một transaction; lỗi -> rollback toàn bộ.
"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.merchant import Merchant
from app.models.transaction import IdempotencyKey, Transaction
from app.models.user import User
from app.models.wallet import Wallet


class InsufficientFunds(HTTPException):
    """Số dư không đủ -> 400."""

    def __init__(self) -> None:
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail="Số dư không đủ")


def _lock_wallet(db: Session, wallet_id: int) -> Wallet:
    """Lấy ví và khoá hàng (FOR UPDATE) nếu backend hỗ trợ."""
    stmt = select(Wallet).where(Wallet.id == wallet_id)
    if db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    wallet = db.scalar(stmt)
    if wallet is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ví")
    return wallet


def _replay(db: Session, user_id: int, key: str) -> Transaction | None:
    """Trả về giao dịch đã tạo trước đó cho idempotency-key (nếu có)."""
    rec = db.scalar(
        select(IdempotencyKey).where(IdempotencyKey.key == key, IdempotencyKey.user_id == user_id)
    )
    if rec is None:
        return None
    return db.get(Transaction, rec.transaction_id)


def _save_key(db: Session, user_id: int, key: str | None, txn: Transaction) -> None:
    if key:
        db.add(IdempotencyKey(key=key, user_id=user_id, transaction_id=txn.id))


def topup(db: Session, user: User, amount: int, key: str | None = None) -> tuple[Transaction, int]:
    """Nạp tiền vào ví của chính user. Trả (giao dịch, số dư mới)."""
    if key and (old := _replay(db, user.id, key)) is not None:
        return old, _lock_wallet(db, old.to_wallet_id).balance

    wallet = _lock_wallet(db, user.wallet.id)
    wallet.balance += amount
    txn = Transaction(txn_type="TOPUP", amount=amount, to_wallet_id=wallet.id, note="Nạp tiền")
    db.add(txn)
    db.flush()
    _save_key(db, user.id, key, txn)
    db.commit()
    db.refresh(txn)
    return txn, wallet.balance


def transfer(
    db: Session,
    sender: User,
    to_phone: str,
    amount: int,
    note: str | None = None,
    key: str | None = None,
) -> tuple[Transaction, int]:
    """Chuyển tiền từ sender sang ví của người có SĐT to_phone. Atomic + idempotent."""
    if key and (old := _replay(db, sender.id, key)) is not None:
        return old, _lock_wallet(db, old.from_wallet_id).balance

    receiver = db.scalar(select(User).where(User.phone == to_phone))
    if receiver is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy người nhận")
    if receiver.id == sender.id:
        raise HTTPException(status_code=400, detail="Không thể chuyển cho chính mình")

    # Khoá theo thứ tự id để tránh deadlock.
    first, second = sorted([sender.wallet.id, receiver.wallet.id])
    _lock_wallet(db, first)
    _lock_wallet(db, second)
    src = db.get(Wallet, sender.wallet.id)
    dst = db.get(Wallet, receiver.wallet.id)

    if src.balance < amount:
        db.rollback()
        raise InsufficientFunds()

    src.balance -= amount
    dst.balance += amount
    txn = Transaction(
        txn_type="TRANSFER",
        amount=amount,
        from_wallet_id=src.id,
        to_wallet_id=dst.id,
        note=note or f"Chuyển tới {to_phone}",
    )
    db.add(txn)
    db.flush()
    _save_key(db, sender.id, key, txn)
    db.commit()
    db.refresh(txn)
    return txn, src.balance


def pay_merchant(
    db: Session,
    user: User,
    merchant_code: str,
    amount: int,
    note: str | None = None,
    key: str | None = None,
) -> tuple[Transaction, int]:
    """Thanh toán cho merchant. Trừ tiền ví user. Atomic + idempotent."""
    if key and (old := _replay(db, user.id, key)) is not None:
        return old, _lock_wallet(db, old.from_wallet_id).balance

    merchant = db.scalar(select(Merchant).where(Merchant.code == merchant_code))
    if merchant is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy merchant")

    wallet = _lock_wallet(db, user.wallet.id)
    if wallet.balance < amount:
        db.rollback()
        raise InsufficientFunds()

    wallet.balance -= amount
    txn = Transaction(
        txn_type="PAYMENT",
        amount=amount,
        from_wallet_id=wallet.id,
        merchant_id=merchant.id,
        note=note or f"Thanh toán {merchant.name}",
    )
    db.add(txn)
    db.flush()
    _save_key(db, user.id, key, txn)
    db.commit()
    db.refresh(txn)
    return txn, wallet.balance
