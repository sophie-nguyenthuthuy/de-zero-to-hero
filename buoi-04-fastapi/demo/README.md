# ViVí — Ví điện tử VN (Demo Buổi 4)

> Khoá học **Data Engineer: Zero to Hero** — Buổi 4: **Web API với FastAPI + PostgreSQL**.
> Một REST API fintech thật: xác thực JWT, chuyển tiền **nguyên tử + idempotent**, sao kê,
> thanh toán merchant, thống kê admin, health check và load test bằng Locust.

Tiền tệ: **VND** lưu dạng **số nguyên (đồng)** — không có phần thập phân.

---

## 1. Kiến trúc

```
                         ┌───────────────────────────────────────────┐
   HTTP (JSON/JWT)       │                  FastAPI app               │
 ───────────────────────▶│  app/main.py  (app factory + CORS + /health)
                         │                                           │
                         │   routers/                                │
                         │   ├── auth       /auth/register|login|me  │
                         │   ├── wallets    /wallets/me|topup|statement
                         │   ├── transfers  /transfers (Idempotency-Key)
                         │   ├── merchants  /merchants  /payments     │
                         │   └── admin      /admin/analytics (role)   │
                         │                                           │
                         │   services/wallet_service.py              │
                         │   (transaction + SELECT ... FOR UPDATE)   │
                         │                                           │
                         │   core/  config · database · security     │
                         └──────────────────┬────────────────────────┘
                                            │ SQLAlchemy 2.x
                                            ▼
                                  ┌──────────────────┐
                                  │   PostgreSQL 16  │
                                  │ users · wallets  │
                                  │ transactions     │
                                  │ merchants        │
                                  │ idempotency_keys │
                                  └──────────────────┘
```

**Thực thể (entities)**

| Bảng              | Vai trò                                                        |
|-------------------|---------------------------------------------------------------|
| `users`           | KYC: họ tên VN, SĐT `09x`, CCCD 12 số, role `user`/`admin`     |
| `wallets`         | 1-1 với user, `balance` VND (BigInteger), luôn ≥ 0            |
| `transactions`    | Sổ cái: `TOPUP`, `TRANSFER`, `PAYMENT`, `WITHDRAW`            |
| `merchants`       | Đơn vị nhận thanh toán (VinMart, Highlands, Grab, EVN…)        |
| `idempotency_keys`| Map `Idempotency-Key` → giao dịch, chống xử lý trùng          |

---

## 2. Luồng xác thực (JWT / OAuth2 password)

```
Client                         API                          DB
  │   POST /auth/register       │                            │
  ├────────────────────────────▶│  hash_password (bcrypt)    │
  │                             ├───────────────────────────▶│ INSERT user + wallet
  │   201 UserOut               │                            │
  │◀────────────────────────────┤                            │
  │                             │                            │
  │   POST /auth/login          │                            │
  │   (form: username=SĐT, pwd) ├──── verify_password ──────▶│ SELECT user
  │   200 { access_token }      │  create_access_token (JWT) │
  │◀────────────────────────────┤   sub=id, role, exp        │
  │                             │                            │
  │   GET /wallets/me           │                            │
  │   Authorization: Bearer ... ├── decode_token → get_user ─▶│
  │   200 WalletOut             │                            │
  │◀────────────────────────────┤                            │
```

JWT chứa `sub` (user id), `role`, `exp`. Endpoint `/admin/*` yêu cầu `role=admin`
(dependency `require_admin`).

---

## 3. Chạy thử 60 giây

### Cách A — Docker (đầy đủ API + PostgreSQL)

```bash
cp .env.example .env
# (tuỳ chọn) sinh JWT secret dev:
python -c "import secrets; print('JWT_SECRET=' + secrets.token_hex(32))"

docker compose up --build         # api :8000 + postgres :5432, tự seed dữ liệu mẫu
open http://localhost:8000/docs   # Swagger UI
```

### Cách B — Test cục bộ, KHÔNG cần Docker (SQLite in-memory)

```bash
make install      # cài dependencies (gồm dev)
make test         # pytest chạy trên SQLite in-memory
make lint         # ruff
make all          # test + lint, kết thúc xanh
```

---

## 4. Ví dụ curl

Dữ liệu seed sẵn (Cách A): `0901234567` / `matkhau123` (5.000.000đ),
`0907654321` / `matkhau123` (2.000.000đ), admin `0988888888` / `admin123`.

```bash
BASE=http://localhost:8000

# 1) Đăng nhập, lấy token
TOKEN=$(curl -s -X POST $BASE/auth/login \
  -d "username=0901234567&password=matkhau123" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2) Xem số dư
curl -s $BASE/wallets/me -H "Authorization: Bearer $TOKEN"
# {"id":1,"user_id":1,"balance":5000000,"currency":"VND"}

# 3) Chuyển 200.000đ cho 0907654321 (idempotent)
curl -s -X POST $BASE/transfers \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: demo-key-001" \
  -H "Content-Type: application/json" \
  -d '{"to_phone":"0907654321","amount":200000,"note":"Trả tiền cà phê"}'
# {"transaction":{"id":...,"txn_type":"TRANSFER","amount":200000,...},"new_balance":4800000}

# Gửi lại cùng Idempotency-Key -> KHÔNG trừ tiền lần 2, trả đúng giao dịch cũ.

# 4) Sao kê (phân trang + lọc)
curl -s "$BASE/wallets/statement?txn_type=TRANSFER&limit=10&offset=0" \
  -H "Authorization: Bearer $TOKEN"

# 5) Thanh toán merchant
curl -s -X POST $BASE/payments \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"merchant_code":"VINMART","amount":35000}'

# 6) Thống kê (admin)
ADMIN=$(curl -s -X POST $BASE/auth/login -d "username=0988888888&password=admin123" \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -s $BASE/admin/analytics -H "Authorization: Bearer $ADMIN"
```

---

## 5. Tính nguyên tử & idempotency (điểm cốt lõi)

- Toàn bộ debit/credit nằm trong **một transaction** SQLAlchemy; lỗi → `rollback` toàn bộ.
- Trên PostgreSQL, hai ví được khoá bằng `SELECT ... FOR UPDATE` (khoá theo thứ tự `id`
  để tránh deadlock) → **chống double-spend** khi hai request chạy song song.
- Số dư không đủ → **HTTP 400** "Số dư không đủ", không thay đổi gì.
- Header `Idempotency-Key`: nếu key đã xử lý, API trả lại **đúng giao dịch cũ** thay vì
  thực hiện lại — an toàn khi client retry.
- Chuyển cho chính mình → **400**.

Xem `tests/test_transfer.py`: happy path, thiếu tiền, replay idempotent, self-transfer.

---

## 6. Load test (Locust)

```bash
# Cần API đang chạy ở :8000 (docker compose up).
make load
# hoặc headless:
locust -f load/locustfile.py --host http://localhost:8000 \
       --users 50 --spawn-rate 5 --run-time 1m --headless
```

Mỗi user ảo: đăng ký SĐT ngẫu nhiên → đăng nhập → nạp tiền → lặp xem số dư /
chuyển tiền / sao kê.

---

## 7. Troubleshooting

**`AttributeError: module 'bcrypt' has no attribute '__about__'`**
`passlib 1.7.x` đọc `bcrypt.__about__.__version__`; bị bỏ từ `bcrypt>=4.1`. Repo này đã
ghim `bcrypt<4.1` trong `pyproject.toml`. Cảnh báo còn lại (nếu có) là vô hại.

**`password cannot be longer than 72 bytes`**
bcrypt chỉ dùng 72 byte đầu. `core/security.py` đã cắt (`_clip`) trước khi hash/verify.

**`DeprecationWarning: datetime.utcnow() is deprecated`**
Toàn bộ code dùng `datetime.now(UTC)` (timezone-aware), **không** dùng `utcnow()`.

**`SELECT ... FOR UPDATE` trên SQLite**
SQLite không hỗ trợ `FOR UPDATE`; service tự bỏ qua (chỉ áp dụng khi dialect là
`postgresql`). SQLite ghi tuần tự nên test vẫn đúng. Production dùng PostgreSQL.

**Cổng 5432/8000 bận** — đổi mapping port trong `docker-compose.yml`.

---

## 8. Cấu trúc thư mục

```
demo/
├── app/
│   ├── main.py            # app factory, CORS, routers, /health, lifespan(create_all+seed)
│   ├── core/              # config.py, database.py, security.py
│   ├── models/            # User, Wallet, Transaction, Merchant, IdempotencyKey
│   ├── schemas/           # Pydantic v2: auth.py, wallet.py
│   ├── routers/           # auth, wallets, transfers, merchants, admin
│   ├── services/          # wallet_service.py (atomic + idempotent)
│   └── seed.py            # dữ liệu mẫu VN
├── tests/                 # test_auth, test_transfer, test_wallets
├── load/locustfile.py
├── Dockerfile · docker-compose.yml · Makefile
└── pyproject.toml · .env.example
```

## 9. Bảng endpoint

| Method | Path                 | Auth   | Mô tả                                   |
|--------|----------------------|--------|-----------------------------------------|
| GET    | `/health`            | —      | Health check                            |
| POST   | `/auth/register`     | —      | Đăng ký + tạo ví                        |
| POST   | `/auth/login`        | —      | Đăng nhập (OAuth2 form) → JWT           |
| GET    | `/auth/me`           | user   | Thông tin user                          |
| GET    | `/wallets/me`        | user   | Số dư                                   |
| POST   | `/wallets/topup`     | user   | Nạp tiền                                |
| GET    | `/wallets/statement` | user   | Sao kê (phân trang + lọc loại)          |
| POST   | `/transfers`         | user   | Chuyển tiền (Idempotency-Key)           |
| GET    | `/merchants`         | —      | Danh sách merchant                      |
| POST   | `/payments`          | user   | Thanh toán merchant (Idempotency-Key)   |
| GET    | `/admin/analytics`   | admin  | Tổng quan + top user                    |
```
