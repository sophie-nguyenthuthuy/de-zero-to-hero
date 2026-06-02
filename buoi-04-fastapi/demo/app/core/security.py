"""Bảo mật: hash mật khẩu (bcrypt), tạo/giải mã JWT, lấy user hiện tại, kiểm tra role.

Lưu ý pitfall:
- passlib + bcrypt: ghim bcrypt<4.1 (xem pyproject) để tránh lỗi
  "AttributeError: module 'bcrypt' has no attribute '__about__'".
- bcrypt giới hạn 72 byte: ta truncate mật khẩu thô trước khi hash/verify.
- Dùng datetime timezone-aware (datetime.now(UTC)), KHÔNG dùng datetime.utcnow() (deprecated).
"""

from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

_BCRYPT_MAX = 72  # bcrypt chỉ dùng 72 byte đầu


def _clip(password: str) -> str:
    """Cắt mật khẩu về tối đa 72 byte để tương thích bcrypt."""
    return password.encode("utf-8")[:_BCRYPT_MAX].decode("utf-8", "ignore")


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng bcrypt."""
    return pwd_context.hash(_clip(password))


def verify_password(plain: str, hashed: str) -> bool:
    """Kiểm tra mật khẩu thô khớp với hash."""
    return pwd_context.verify(_clip(plain), hashed)


def create_access_token(subject: str, role: str) -> str:
    """Tạo JWT chứa sub (user id) và role, có thời hạn."""
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_min)
    payload = {"sub": str(subject), "role": role, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Giải mã JWT, raise JWTError nếu sai/hết hạn."""
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


_credentials_exc = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Không xác thực được token",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Dependency: giải mã token, trả về User tương ứng."""
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            raise _credentials_exc
    except JWTError as exc:
        raise _credentials_exc from exc

    user = db.scalar(select(User).where(User.id == int(user_id)))
    if user is None:
        raise _credentials_exc
    return user


def require_admin(current: User = Depends(get_current_user)) -> User:
    """Dependency: chỉ cho phép user có role=admin."""
    if current.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yêu cầu quyền admin",
        )
    return current
