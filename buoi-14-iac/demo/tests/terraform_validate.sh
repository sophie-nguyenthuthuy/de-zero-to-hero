#!/usr/bin/env bash
# Kiểm tra định dạng + cú pháp Terraform.
# Chạy: bash tests/terraform_validate.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TF_DIR="${ROOT}/terraform"

if ! command -v terraform >/dev/null 2>&1; then
  echo "[skip] Terraform chưa cài -> bỏ qua fmt/validate."
  echo "       Cài: https://developer.hashicorp.com/terraform/install"
  exit 0
fi

echo "[1/3] terraform fmt -check (đệ quy)"
terraform -chdir="${TF_DIR}" fmt -check -recursive

echo "[2/3] terraform init -backend=false (offline)"
terraform -chdir="${TF_DIR}" init -backend=false -input=false >/dev/null

echo "[3/3] terraform validate"
terraform -chdir="${TF_DIR}" validate

echo "OK: Terraform hợp lệ."
