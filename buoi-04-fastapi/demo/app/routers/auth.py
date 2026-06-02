"""Router xác thực: đăng ký, đăng nhập (OAuth2 password flow), thông tin /me."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.auth import RegisterIn, Token, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> User:
    """Đăng ký user mới + tạo ví số dư 0."""
    exists = db.scalar(
        select(User).where(or_(User.phone == payload.phone, User.cccd == payload.cccd))
    )
    if exists:
        raise HTTPException(status_code=409, detail="SĐT hoặc CCCD đã tồn tại")

    user = User(
        full_name=payload.full_name,
        phone=payload.phone,
        cccd=payload.cccd,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role="user",
    )
    user.wallet = Wallet(balance=0)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    """Đăng nhập: username = SĐT. Trả JWT bearer."""
    user = db.scalar(select(User).where(User.phone == form.username))
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="SĐT hoặc mật khẩu không đúng",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(subject=user.id, role=user.role)
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def me(current: User = Depends(get_current_user)) -> User:
    """Thông tin user đang đăng nhập."""
    return current
