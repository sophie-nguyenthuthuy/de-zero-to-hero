# Buổi 14 — Infrastructure as Code + DataOps · Nền tảng ĐiệnLực

Demo **production-grade** dựng hạ tầng cho một nền tảng *smart-metering* công-tơ
điện VN bằng **Terraform mô-đun**, chạy **HOÀN TOÀN OFFLINE** nhờ provider
`kreuzwerker/docker` (provision container/volume/network ngay trên Docker cục bộ)
và **LocalStack** giả lập S3 — không cần tài khoản cloud.

Nền tảng gồm 4 thành phần được "code hóa":

1. **network** — docker network nội bộ.
2. **database** — Postgres + volume + init SQL kho marts công-tơ.
3. **storage** — LocalStack S3 chứa file CSV thô (`meter_id, customer, kWh, tỉnh, timestamp`).
4. **ingestion** — dịch vụ Python (build từ `app/`) đọc chỉ số → ghi Postgres marts theo lịch.

---

## 1. Kiến trúc IaC / DataOps

```
                        ┌──────────────────────────────────────────┐
                        │           Terraform (root module)         │
                        │   main.tf · variables.tf · outputs.tf     │
                        │   versions.tf · envs/{dev,staging,prod}   │
                        └───────────────────┬──────────────────────┘
                                            │ gọi modules
        ┌───────────────┬───────────────────┼───────────────────┬──────────────┐
        ▼               ▼                    ▼                   ▼              │
  ┌──────────┐   ┌────────────┐      ┌──────────────┐   ┌──────────────┐       │
  │ network  │   │  database  │      │   storage    │   │  ingestion   │       │
  │ docker   │   │ postgres   │      │ localstack   │   │ build app/   │       │
  │ network  │   │ + volume   │      │  S3 bucket   │   │ N replicas   │       │
  └────┬─────┘   └─────┬──────┘      └──────┬───────┘   └──────┬───────┘       │
       │ dienluc-net   │ marts.*           │ raw bucket       │ ENV cron      │
       └───────────────┴───────────────────┴──────────────────┘               │
                                            │ provider docker                  │
                                            ▼                                  │
                              ┌─────────────────────────────┐                 │
                              │      Docker daemon cục bộ     │ ◄───────────────┘
                              └─────────────────────────────┘

  Luồng dữ liệu DataOps:
    generate_meters.py ──► CSV thô ──► (S3 LocalStack) ──► ingest_meters.py
        transform THUẦN (validate/dedupe) ──► UPSERT ──► marts.meter_readings
                                                       └► marts.consumption_by_tinh
```

### Terraform: module · state · tfvars · workspace

- **Module**: mỗi thành phần là một module độc lập trong `terraform/modules/*`
  (có `variables.tf` / `main.tf` / `outputs.tf` riêng). Root `main.tf` chỉ "đi dây".
  → tái sử dụng, test, thay thế từng phần.
- **State**: `terraform.tfstate` ghi nhận tài nguyên thật ↔ code. Demo dùng state
  cục bộ (`-backend=false` để init offline). Prod thật → backend từ xa (S3+DynamoDB
  / GCS) có khóa state. State **không commit** (`.gitignore`).
- **tfvars**: tách cấu hình theo môi trường ở `terraform/envs/`. Cùng một code,
  khác `-var-file` → khác subnet/port/replicas/batch. Mật khẩu **không** nằm trong
  tfvars; truyền qua `TF_VAR_postgres_password`.
- **Workspace**: cách thứ hai để tách state nhiều môi trường trên cùng backend:
  `terraform workspace new staging`. Demo này ưu tiên **tfvars + thư mục state**
  cho rõ ràng; nêu workspace để bạn biết lựa chọn thay thế.

---

## 2. Môi trường dev / staging / prod (promotion flow)

| Thuộc tính        | dev            | staging         | prod              |
|-------------------|----------------|-----------------|-------------------|
| subnet            | 172.28/16      | 172.29/16       | 172.30/16         |
| postgres_port     | 5432           | 5433            | 5434              |
| ingest replicas   | 1              | 2               | 3                 |
| batch_size        | 200            | 500             | 1000              |
| cron              | */30           | */15            | */5               |
| deploy            | local / tự do  | tự động sau merge | gate duyệt thủ công |

```
  code (PR) ──► CI xanh ──► merge main ──► CD apply STAGING (tự động)
                                              │
                                              ▼  (workflow_dispatch + reviewer duyệt)
                                          CD apply PROD  ◄── required reviewers gate
```

Quy tắc promotion: **không bao giờ** sửa prod trực tiếp. Mọi thay đổi đi qua
`dev → staging → prod`, cùng một code, chỉ đổi tfvars + secret.

---

## 3. CI/CD pipeline

`.github/workflows/ci.yml` (chạy mỗi PR / push main):

| Stage        | Việc làm                                              |
|--------------|-------------------------------------------------------|
| `fmt-lint`   | `terraform fmt -check` + TFLint (chuẩn đặt tên, biến) |
| `validate`   | `terraform init -backend=false` + `validate`          |
| `security`   | Checkov quét cấu hình (soft_fail demo; prod → chặn)   |
| `test`       | `pytest` hàm transform THUẦN                           |
| `plan`       | `terraform plan` env dev (offline) — xem diff hạ tầng |
| `build-image`| `docker build` image ingest (không push)              |

`.github/workflows/cd.yml` (gated deploy):

- `deploy-staging`: tự động sau khi merge `main`, dùng GitHub **Environment**
  `staging` (có thể bật required reviewers).
- `deploy-prod`: chỉ chạy `workflow_dispatch` + `environment == prod`, qua
  Environment `prod` có **Required reviewers** → người duyệt mới `apply`.

Secrets: `TF_VAR_postgres_password` lấy từ `secrets.PG_PASSWORD_*`, **không** nằm
trong repo. CI dùng giá trị dummy chỉ để `plan` chạy được offline.

---

## 4. Chạy thử

Yêu cầu: Docker (cho apply), Python 3.11+. Terraform tùy chọn — nếu chưa có,
unit test vẫn chạy được.

```bash
# 0) Vào thư mục demo
cd buoi-14-iac/demo

# 1) Unit test logic ingest (THUẦN, không cần Docker/Terraform)
make test

# 2) Sinh thử dữ liệu công-tơ VN
make gen N=20

# 3) (Có Terraform) kiểm tra fmt + validate
make fmt validate

# 4) plan OFFLINE cho từng môi trường (không tạo gì thật)
export TF_VAR_postgres_password='local-only-pw'
make plan ENV=dev
make plan ENV=staging
make plan ENV=prod

# 5) (Có Docker) apply thật — dựng network + postgres + localstack + ingest
make apply ENV=dev
docker ps                          # xem container dienluc-dev-*
make destroy ENV=dev               # dọn sạch

# 6) Pipeline CI cục bộ (fmt-check + validate + lint + test + security)
make ci

# 7) Quét bảo mật (nếu có checkov/tfsec)
make security
```

> **Vì sao chạy offline được?** Provider `kreuzwerker/docker` nói chuyện trực tiếp
> với Docker daemon cục bộ; `terraform init -backend=false` không cần backend từ xa;
> LocalStack thay cho AWS S3 thật. Nhờ đó `init/validate/plan` (và cả `apply` nếu
> có Docker) chạy không cần một dòng credential cloud nào.

### Các lệnh Makefile

`make help` liệt kê: `init fmt validate lint plan apply destroy test test-tf
gen security build clean ci all`.

---

## 5. Cây thư mục

```
demo/
├── README.md                # tài liệu này
├── Makefile                 # tự động hóa init/validate/plan/test/ci...
├── .gitignore .tflint.hcl
├── terraform/
│   ├── main.tf variables.tf outputs.tf versions.tf
│   ├── modules/{network,database,storage,ingestion}/
│   └── envs/{dev,staging,prod}.tfvars
├── app/                     # dịch vụ ingest công-tơ (Python) + Dockerfile
│   ├── ingest_meters.py generate_meters.py requirements.txt Dockerfile
├── policies/                # checkov note + OPA/conftest rego
├── tests/                   # test_ingest.py + terraform_validate.sh
└── .github/workflows/       # ci.yml + cd.yml (gated deploy)
```
