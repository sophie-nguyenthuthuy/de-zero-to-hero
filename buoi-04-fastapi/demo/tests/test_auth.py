"""Test xác thực: đăng ký, đăng nhập, JWT, /me, sai mật khẩu 401."""

from tests.conftest import login, register


def test_register_creates_user_and_wallet(client):
    r = register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["phone"] == "0901234567"
    assert body["role"] == "user"
    assert "hashed_password" not in body


def test_register_duplicate_phone(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    r = register(client, "Người Khác", "0901234567", "099999999999")
    assert r.status_code == 409


def test_register_invalid_phone(client):
    r = register(client, "Sai SĐT", "12345", "012345678901")
    assert r.status_code == 422


def test_login_and_me(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    headers = login(client, "0901234567")
    r = client.get("/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["phone"] == "0901234567"


def test_login_wrong_password(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    r = client.post("/auth/login", data={"username": "0901234567", "password": "sai"})
    assert r.status_code == 401


def test_me_requires_token(client):
    r = client.get("/auth/me")
    assert r.status_code == 401


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
