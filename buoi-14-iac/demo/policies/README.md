# Policies — quét bảo mật & chính sách hạ tầng

Thư mục này chứa "policy-as-code" cho pipeline DataOps ĐiệnLực.

## 1. checkov / tfsec (quét static Terraform)

Cài & chạy:

```bash
pip install checkov          # hoặc: brew install checkov
checkov -d terraform/        # quét toàn bộ module

# hoặc tfsec
brew install tfsec
tfsec terraform/
```

`make security` tự dò checkov rồi tới tfsec; không có thì bỏ qua (không fail).

Trong CI (`.github/workflows/ci.yml`), job `security` chạy checkov với
`soft_fail: true` cho demo — môi trường thật nên gỡ để **chặn merge**.

## 2. OPA / conftest (policy tùy chỉnh trên terraform plan)

File `meter_policy.rego` minh họa 2 luật:

- Mọi container phải có nhãn `environment`.
- Postgres không được expose mật khẩu rỗng / mặc định ra prod.

Chạy:

```bash
cd terraform
terraform plan -var-file=envs/prod.tfvars -out=tf.plan
terraform show -json tf.plan > plan.json
conftest test plan.json --policy ../policies
```

## 3. Secrets

- KHÔNG commit mật khẩu thật. `postgres_password` truyền qua biến môi trường
  `TF_VAR_postgres_password` hoặc GitHub Actions secret.
- `.gitignore` đã loại `*.tfstate`, `.env`, `secrets.auto.tfvars`.
