"""Cấu hình tập trung cho pipeline claims BảoHiểmAn.

Tất cả tham số (đường dẫn, ngưỡng data-quality, ngưỡng anomaly) gom về 1 chỗ
để DAG, run_local và test dùng chung — tránh "magic number" rải rác.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- Đường dẫn ----------------------------------------------------------------
# DATA_DIR có thể override qua env (Airflow container mount khác máy local).
REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("CLAIMS_DATA_DIR", REPO_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
STAGING_DIR = DATA_DIR / "staging"
WAREHOUSE_DIR = DATA_DIR / "warehouse"
QUARANTINE_DIR = DATA_DIR / "quarantine"

RAW_CLAIMS_FILE = RAW_DIR / "claims_raw.csv"
POLICY_DIM_FILE = RAW_DIR / "policy_dim.csv"

# --- Domain hằng số -----------------------------------------------------------
# Loại bảo hiểm hợp lệ.
INSURANCE_TYPES = ("xe", "suc_khoe", "nha")

# Trạng thái yêu cầu bồi thường hợp lệ.
CLAIM_STATUSES = ("cho_duyet", "da_duyet", "tu_choi")

# --- Ngưỡng Data Quality (DQ gate) -------------------------------------------
# Số tiền bồi thường (VND) phải > 0 và <= trần. Trên trần coi là dữ liệu bẩn.
MIN_CLAIM_AMOUNT = 1
MAX_CLAIM_AMOUNT = 5_000_000_000  # 5 tỷ VND — trần hợp lý cho demo

# Tỉ lệ bản ghi lỗi tối đa cho phép trước khi DQ gate FAIL toàn pipeline.
# Vượt ngưỡng này -> nhánh quarantine (BranchPythonOperator) được kích hoạt.
MAX_BAD_RECORD_RATIO = 0.15

# --- Ngưỡng Anomaly / fraud-ish ----------------------------------------------
# Claim bị gắn cờ nếu amount > AVG(amount theo loại) * hệ số này.
ANOMALY_AMOUNT_MULTIPLIER = 3.0

# Số claim của cùng 1 policy vượt ngưỡng này trong batch -> tần suất bất thường.
HIGH_FREQUENCY_THRESHOLD = 3

# loss_ratio = claim_amount / sum_insured. Vượt ngưỡng -> rủi ro cao.
HIGH_LOSS_RATIO = 0.8

# --- OpenLineage --------------------------------------------------------------
OPENLINEAGE_URL = os.environ.get("OPENLINEAGE_URL", "")  # rỗng => emit no-op
OPENLINEAGE_NAMESPACE = os.environ.get("OPENLINEAGE_NAMESPACE", "baohieman")
