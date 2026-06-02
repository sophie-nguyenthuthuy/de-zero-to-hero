"""Test ví: số dư, nạp tiền, sao kê phân trang + lọc theo loại; admin analytics."""

from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models.user import User
from app.models.wallet import Wallet
from tests.conftest import login, register


def test_topup_and_balance(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    h = login(client, "0901234567")
    assert client.get("/wallets/me", headers=h).json()["balance"] == 0
    r = client.post("/wallets/topup", json={"amount": 500_000}, headers=h)
    assert r.status_code == 200
    assert r.json()["new_balance"] == 500_000


def test_statement_pagination_and_filter(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    register(client, "Trần Thị Bình", "0907654321", "098765432109")
    h = login(client, "0901234567")
    client.post("/wallets/topup", json={"amount": 1_000_000}, headers=h)
    for _ in range(3):
        client.post("/transfers", json={"to_phone": "0907654321", "amount": 10_000}, headers=h)

    # Tổng = 1 TOPUP + 3 TRANSFER = 4.
    full = client.get("/wallets/statement", headers=h).json()
    assert full["total"] == 4

    # Phân trang: limit 2.
    page = client.get("/wallets/statement?limit=2&offset=0", headers=h).json()
    assert len(page["items"]) == 2
    assert page["limit"] == 2

    # Lọc theo loại TRANSFER.
    only_t = client.get("/wallets/statement?txn_type=TRANSFER", headers=h).json()
    assert only_t["total"] == 3
    assert all(i["txn_type"] == "TRANSFER" for i in only_t["items"])


def _make_admin(db):
    admin = User(
        full_name="Quản Trị",
        phone="0988888888",
        cccd="099999999999",
        role="admin",
        hashed_password=hash_password("admin123"),
    )
    admin.wallet = Wallet(balance=0)
    db.add(admin)
    db.commit()


def test_admin_analytics_requires_role(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    h = login(client, "0901234567")
    r = client.get("/admin/analytics", headers=h)
    assert r.status_code == 403


def test_admin_analytics_ok(client):
    db = next(app.dependency_overrides[get_db]())
    _make_admin(db)

    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    h_a = login(client, "0901234567")
    client.post("/wallets/topup", json={"amount": 1_000_000}, headers=h_a)

    h_admin = login(client, "0988888888", "admin123")
    r = client.get("/admin/analytics", headers=h_admin)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total_users"] >= 2
    assert data["total_balance"] >= 1_000_000
    assert len(data["top_users"]) >= 1
