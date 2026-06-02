"""Schema xác thực: đăng ký, đăng nhập, token, thông tin user."""

import re
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

# SĐT VN: bắt đầu 0, đầu số di động hợp lệ, tổng 10 số.
_PHONE_RE = re.compile(r"^0\d{9}$")
_CCCD_RE = re.compile(r"^\d{12}$")


class RegisterIn(BaseModel):
    """Dữ liệu đăng ký người dùng mới (KYC cơ bản)."""

    full_name: str = Field(min_length=2, max_length=120, examples=["Nguyễn Văn An"])
    phone: str = Field(examples=["0901234567"])
    cccd: str = Field(examples=["012345678901"])
    email: EmailStr | None = None
    password: str = Field(min_length=6, max_length=128, examples=["matkhau123"])

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        if not _PHONE_RE.match(v):
            raise ValueError("SĐT phải gồm 10 số và bắt đầu bằng 0 (vd 0901234567)")
        return v

    @field_validator("cccd")
    @classmethod
    def check_cccd(cls, v: str) -> str:
        if not _CCCD_RE.match(v):
            raise ValueError("CCCD phải gồm đúng 12 chữ số")
        return v


class LoginIn(BaseModel):
    """Đăng nhập bằng SĐT + mật khẩu (dùng cho JSON; OAuth2 form dùng riêng)."""

    phone: str
    password: str


class Token(BaseModel):
    """Token trả về sau đăng nhập."""

    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    """Thông tin user công khai (không lộ mật khẩu)."""

    model_config = {"from_attributes": True}

    id: int
    full_name: str
    phone: str
    email: EmailStr | None = None
    role: str
    created_at: datetime
