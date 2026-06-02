# Makefile tự động hóa DataOps cho nền tảng ĐiệnLực IaC.
# Dùng biến ENV để chọn môi trường: make plan ENV=staging

SHELL      := /bin/bash
TF_DIR     := terraform
ENV        ?= dev
TFVARS     := envs/$(ENV).tfvars
PY         ?= python3

# Cờ init offline: không cần backend từ xa.
INIT_FLAGS := -backend=false -input=false

.DEFAULT_GOAL := help

.PHONY: help init fmt fmt-check validate lint plan apply destroy \
        test test-tf gen security build clean ci all

help: ## Hiện danh sách lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "} {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

init: ## terraform init (offline, không backend)
	cd $(TF_DIR) && terraform init $(INIT_FLAGS)

fmt: ## Định dạng lại file .tf
	cd $(TF_DIR) && terraform fmt -recursive

fmt-check: ## Kiểm tra định dạng (CI)
	cd $(TF_DIR) && terraform fmt -check -recursive

validate: init ## terraform validate
	cd $(TF_DIR) && terraform validate

lint: ## Chạy tflint (nếu có cài)
	@if command -v tflint >/dev/null 2>&1; then \
		tflint --init >/dev/null 2>&1 || true; \
		tflint --recursive --chdir=$(TF_DIR); \
	else \
		echo "[skip] tflint chưa cài -> bỏ qua lint."; \
	fi

plan: init ## terraform plan cho ENV (offline)
	cd $(TF_DIR) && terraform plan -var-file=$(TFVARS) -input=false

apply: init ## terraform apply cho ENV (cần Docker chạy)
	cd $(TF_DIR) && terraform apply -var-file=$(TFVARS) -auto-approve

destroy: ## Hủy hạ tầng ENV
	cd $(TF_DIR) && terraform destroy -var-file=$(TFVARS) -auto-approve

gen: ## Sinh dữ liệu công-tơ mẫu (N=số bản ghi)
	$(PY) app/generate_meters.py $(or $(N),100)

test: ## Chạy unit test Python (pytest, fallback unittest)
	@if $(PY) -m pytest --version >/dev/null 2>&1; then \
		$(PY) -m pytest -q tests/; \
	else \
		echo "[info] pytest không có -> dùng unittest"; \
		$(PY) -m unittest discover -s tests -p 'test_*.py' -v; \
	fi

test-tf: ## Kiểm tra fmt + validate Terraform
	bash tests/terraform_validate.sh

security: ## Quét bảo mật (checkov/tfsec nếu có)
	@if command -v checkov >/dev/null 2>&1; then \
		checkov -d $(TF_DIR) --quiet || true; \
	elif command -v tfsec >/dev/null 2>&1; then \
		tfsec $(TF_DIR) || true; \
	else \
		echo "[skip] checkov/tfsec chưa cài -> xem policies/."; \
	fi

build: ## Build image dịch vụ ingest
	docker build -t dienluc/meter-ingestion:local app/

clean: ## Dọn state/cache local
	rm -rf $(TF_DIR)/.terraform $(TF_DIR)/.terraform.lock.hcl
	rm -rf .pytest_cache app/__pycache__ tests/__pycache__
	find . -name '*.tfplan' -delete 2>/dev/null || true

ci: fmt-check validate lint test security ## Pipeline CI cục bộ
	@echo "CI cục bộ HOÀN TẤT."

all: clean ci plan ## Dọn + CI + plan
	@echo "Tất cả bước HOÀN TẤT cho ENV=$(ENV)."
