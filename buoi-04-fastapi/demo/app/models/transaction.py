"""Model Transaction (sổ cái) và IdempotencyKey (chống xử lý trùng)."""

from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _now() -> datetime:
    return datetime.now(UTC)


# Các loại giao dịch hợp lệ.
TXN_TYPES = ("TOPUP", "TRANSFER", "PAYMENT", "WITHDRAW")


class Transaction(Base):
    """Một bản ghi sổ cái. amount luôn dương (VND đồng); chiều tiền suy từ from/to."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    txn_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Ví nguồn (None nếu là TOPUP từ ngoài vào).
    from_wallet_id: Mapped[int | None] = mapped_column(
        ForeignKey("wallets.id"), nullable=True, index=True
    )
    # Ví đích (None nếu là WITHDRAW/PAYMENT ra ngoài).
    to_wallet_id: Mapped[int | None] = mapped_column(
        ForeignKey("wallets.id"), nullable=True, index=True
    )
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="SUCCESS", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)


class IdempotencyKey(Base):
    """Lưu key idempotency -> id giao dịch đã tạo, đảm bảo replay trả cùng kết quả."""

    __tablename__ = "idempotency_keys"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
