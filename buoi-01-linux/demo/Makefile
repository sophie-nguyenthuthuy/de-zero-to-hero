# =============================================================================
# Makefile — pipeline xu ly log giao nhan GiaoNhanh (Buoi 1: Linux/Shell)
# -----------------------------------------------------------------------------
# Cac target chinh:
#   make gen-data      Sinh log raw gia lap (bin/generate_logs.sh)
#   make run           Chay full pipeline tren data/raw (ingest->transform->report)
#   make report        Chay lai buoc report (gia su da co processed/)
#   make test          Chay self-test tren sample/ co dinh (assert KPI)
#   make clean         Xoa toan bo du lieu sinh ra (raw/staging/.../logs)
#   make all           clean -> gen-data -> run  (ket thuc xanh)
#   make install-cron  Huong dan cai crontab hang ngay
# =============================================================================

SHELL    := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c

ROOT     := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
BIN      := $(ROOT)/bin
DAYS     ?= 3
SEED     ?= 42

.DEFAULT_GOAL := all
.PHONY: all gen-data run report test clean install-cron help

help: ## Hien thi danh sach target
	@echo "GiaoNhanh pipeline — cac target:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

gen-data: ## Sinh log raw gia lap (DAYS=3 SEED=42)
	@"$(BIN)/generate_logs.sh" -d $(DAYS) -s $(SEED)

run: ## Chay full pipeline tren data/raw
	@"$(ROOT)/pipeline.sh"

report: ## Chay lai buoc report tu processed/
	@"$(BIN)/report.sh"

test: ## Self-test tren sample/ (assert KPI cu the)
	@bash "$(ROOT)/tests/test_pipeline.sh"

clean: ## Xoa du lieu sinh ra + log
	@rm -rf "$(ROOT)/data/raw" "$(ROOT)/data/staging" "$(ROOT)/data/rejects" \
	        "$(ROOT)/data/processed" "$(ROOT)/data/reports" "$(ROOT)/logs"
	@echo "Da don sach data/* va logs/."

all: clean gen-data run ## Chay full tu trang thai sach -> ket thuc xanh
	@echo ""
	@echo "==> make all HOAN TAT. Xem bao cao trong data/reports/."

install-cron: ## Huong dan cai crontab
	@echo "De cai cron chay hang ngay 01:00, chay:"
	@echo "  crontab -l 2>/dev/null | cat - '$(ROOT)/cron/giaonhanh.cron' | crontab -"
	@echo "Hoac mo chinh sua: crontab -e  roi dan noi dung cron/giaonhanh.cron"
	@echo "Luu y: sua duong dan tuyet doi trong file cron cho khop voi: $(ROOT)"
