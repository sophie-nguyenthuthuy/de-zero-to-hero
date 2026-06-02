"""Test chuyển tiền: happy path, thiếu tiền, idempotency replay, self-transfer, atomicity."""

from tests.conftest import login, register


def _setup_two_users(client):
    register(client, "Nguyễn Văn An", "0901234567", "012345678901")
    register(client, "Trần Thị Bình", "0907654321", "098765432109")
    h_a = login(client, "0901234567")
    h_b = login(client, "0907654321")
    # Nạp 1.000.000 cho A.
    client.post("/wallets/topup", json={"amount": 1_000_000}, headers=h_a)
    return h_a, h_b


def test_transfer_happy_path(client):
    h_a, h_b = _setup_two_users(client)
    r = client.post("/transfers", json={"to_phone": "0907654321", "amount": 300_000}, headers=h_a)
    assert r.status_code == 200, r.text
    assert r.json()["new_balance"] == 700_000
    # Người nhận tăng tương ứng.
    rb = client.get("/wallets/me", headers=h_b)
    assert rb.json()["balance"] == 300_000


def test_transfer_insufficient_funds(client):
    h_a, _ = _setup_two_users(client)
    r = client.post("/transfers", json={"to_phone": "0907654321", "amount": 9_999_999}, headers=h_a)
    assert r.status_code == 400
    assert "đủ" in r.json()["detail"]
    # Số dư A không đổi.
    assert client.get("/wallets/me", headers=h_a).json()["balance"] == 1_000_000


def test_transfer_self_rejected(client):
    h_a, _ = _setup_two_users(client)
    r = client.post("/transfers", json={"to_phone": "0901234567", "amount": 1000}, headers=h_a)
    assert r.status_code == 400


def test_transfer_zero_amount_rejected(client):
    h_a, _ = _setup_two_users(client)
    r = client.post("/transfers", json={"to_phone": "0907654321", "amount": 0}, headers=h_a)
    assert r.status_code == 422


def test_transfer_idempotency_replay(client):
    h_a, h_b = _setup_two_users(client)
    headers = {**h_a, "Idempotency-Key": "txn-abc-123"}
    body = {"to_phone": "0907654321", "amount": 200_000}

    r1 = client.post("/transfers", json=body, headers=headers)
    r2 = client.post("/transfers", json=body, headers=headers)
    assert r1.status_code == 200 and r2.status_code == 200
    # Cùng giao dịch, không trừ tiền hai lần.
    assert r1.json()["transaction"]["id"] == r2.json()["transaction"]["id"]
    assert client.get("/wallets/me", headers=h_a).json()["balance"] == 800_000
    assert client.get("/wallets/me", headers=h_b).json()["balance"] == 200_000


def test_transfer_to_unknown_receiver(client):
    h_a, _ = _setup_two_users(client)
    r = client.post("/transfers", json={"to_phone": "0900000000", "amount": 1000}, headers=h_a)
    assert r.status_code == 404


def test_payment_to_merchant(client):
    from app.core.database import get_db
    from app.main import app
    from app.models.merchant import Merchant

    # Tạo merchant trực tiếp qua DB override.
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    db.add(Merchant(name="VinMart", code="VINMART", category="sieu_thi"))
    db.commit()

    h_a, _ = _setup_two_users(client)
    r = client.post("/payments", json={"merchant_code": "VINMART", "amount": 50_000}, headers=h_a)
    assert r.status_code == 200, r.text
    assert r.json()["new_balance"] == 950_000
