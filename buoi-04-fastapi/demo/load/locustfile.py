"""Load test ViVí bằng Locust.

Mỗi user ảo: đăng ký (SĐT ngẫu nhiên) -> đăng nhập -> nạp tiền,
rồi lặp: xem số dư / chuyển tiền cho người nhận cố định / sao kê.

Chạy:
    locust -f load/locustfile.py --host http://localhost:8000
Headless:
    locust -f load/locustfile.py --host http://localhost:8000 \
        --users 50 --spawn-rate 5 --run-time 1m --headless
"""

import random

from locust import HttpUser, between, task

# Người nhận cố định (được seed sẵn trong docker-compose). Nếu chưa có, transfer 404 - chấp nhận.
RECEIVER_PHONE = "0907654321"


def _rand_phone() -> str:
    return "09" + "".join(random.choices("0123456789", k=8))


def _rand_cccd() -> str:
    return "".join(random.choices("0123456789", k=12))


class WalletUser(HttpUser):
    """Một người dùng ví điển hình."""

    wait_time = between(0.5, 2.0)

    def on_start(self) -> None:
        """Đăng ký + đăng nhập + nạp tiền khởi tạo."""
        phone = _rand_phone()
        pw = "matkhau123"
        self.client.post(
            "/auth/register",
            json={
                "full_name": "Tải Thử",
                "phone": phone,
                "cccd": _rand_cccd(),
                "password": pw,
            },
            name="/auth/register",
        )
        resp = self.client.post(
            "/auth/login", data={"username": phone, "password": pw}, name="/auth/login"
        )
        if resp.status_code != 200:
            self.headers = {}
            return
        token = resp.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {token}"}
        self.client.post(
            "/wallets/topup", json={"amount": 1_000_000}, headers=self.headers,
            name="/wallets/topup",
        )

    @task(3)
    def check_balance(self) -> None:
        self.client.get("/wallets/me", headers=self.headers, name="/wallets/me")

    @task(2)
    def do_transfer(self) -> None:
        self.client.post(
            "/transfers",
            json={"to_phone": RECEIVER_PHONE, "amount": random.randint(1000, 20000)},
            headers=self.headers,
            name="/transfers",
        )

    @task(1)
    def statement(self) -> None:
        self.client.get(
            "/wallets/statement?limit=10", headers=self.headers, name="/wallets/statement"
        )
