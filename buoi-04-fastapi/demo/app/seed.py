"""Seed dữ liệu mẫu VN: users (gồm 1 admin), ví có số dư, merchants.

Chạy độc lập:  python -m app.seed
Hoặc gọi seed_if_empty() từ startup.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.merchant import Merchant
from app.models.user import User
from app.models.wallet import Wallet

_USERS = [
    # (full_name, phone, cccd, role, balance, password)
    ("Nguyễn Văn An", "0901234567", "012345678901", "user", 5_000_000, "matkhau123"),
    ("Trần Thị Bình", "0907654321", "098765432109", "user", 2_000_000, "matkhau123"),
    ("Lê Hoàng Cường", "0912345678", "024681357902", "user", 750_000, "matkhau123"),
    ("Phạm Quản Trị", "0988888888", "099999999999", "admin", 0, "admin123"),
]

_MERCHANTS = [
    ("VinMart Nguyễn Trãi", "VINMART", "sieu_thi"),
    ("Highlands Coffee", "HIGHLANDS", "an_uong"),
    ("Grab Việt Nam", "GRAB", "di_chuyen"),
    ("EVN Điện lực", "EVN", "tien_ich"),
]


def seed(db: Session) -> None:
    """Chèn dữ liệu mẫu (giả định bảng đang trống)."""
    for full_name, phone, cccd, role, balance, pw in _USERS:
        u = User(
            full_name=full_name,
            phone=phone,
            cccd=cccd,
            role=role,
            hashed_password=hash_password(pw),
        )
        u.wallet = Wallet(balance=balance)
        db.add(u)

    for name, code, category in _MERCHANTS:
        db.add(Merchant(name=name, code=code, category=category))

    db.commit()


def seed_if_empty(db: Session) -> None:
    """Chỉ seed khi chưa có user nào (idempotent ở mức khởi động)."""
    count = db.scalar(select(func.count()).select_from(User)) or 0
    if count == 0:
        seed(db)


def main() -> None:
    """Tạo bảng (nếu chưa) rồi seed."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_if_empty(db)
        print("Đã seed dữ liệu mẫu ViVí.")  # noqa: T201


if __name__ == "__main__":
    main()
