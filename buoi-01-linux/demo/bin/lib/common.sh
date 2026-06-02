#!/usr/bin/env bash
# =============================================================================
# common.sh — thư viện dùng chung cho pipeline GiaoNhanh
# -----------------------------------------------------------------------------
# Cung cấp: log()/die(), require_cmd(), màu sắc, timestamp, các hằng số đường dẫn.
# File này được "source" vào các script khác, KHÔNG chạy trực tiếp.
# =============================================================================

# --- Không tự bật set -euo pipefail ở đây vì khi được source vào shell tương
#     tác có thể gây thoát đột ngột. Mỗi script tự bật ở đầu file của nó.

# --- Đường dẫn gốc của demo (thư mục cha của bin/) ----------------------------
# BASH_SOURCE[0] là chính file common.sh -> đi lên 2 cấp: lib -> bin -> demo
COMMON_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEMO_ROOT="$(cd "${COMMON_LIB_DIR}/../.." && pwd)"
export DEMO_ROOT

# --- Các thư mục dữ liệu chuẩn ------------------------------------------------
export DATA_DIR="${DEMO_ROOT}/data"
export RAW_DIR="${DATA_DIR}/raw"
export STAGING_DIR="${DATA_DIR}/staging"
export REJECTS_DIR="${DATA_DIR}/rejects"
export PROCESSED_DIR="${DATA_DIR}/processed"
export REPORTS_DIR="${DATA_DIR}/reports"
export LOGS_DIR="${DEMO_ROOT}/logs"

# --- Màu sắc (tự tắt nếu không phải terminal) --------------------------------
if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'
  C_RED=$'\033[0;31m'
  C_GREEN=$'\033[0;32m'
  C_YELLOW=$'\033[0;33m'
  C_BLUE=$'\033[0;34m'
  C_BOLD=$'\033[1m'
else
  C_RESET=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""; C_BOLD=""
fi
export C_RESET C_RED C_GREEN C_YELLOW C_BLUE C_BOLD

# --- Timestamp tiện ích -------------------------------------------------------
# ts        : dạng đọc được cho log    -> 2026-06-02 01:00:00
# ts_compact: dạng dùng cho tên file   -> 20260602_010000
ts()         { date '+%Y-%m-%d %H:%M:%S'; }
ts_compact() { date '+%Y%m%d_%H%M%S'; }
today()      { date '+%Y-%m-%d'; }

# --- Logging ------------------------------------------------------------------
# log <LEVEL> <message...> : in ra stderr kèm timestamp + màu.
log() {
  local level="$1"; shift
  local color="$C_BLUE"
  case "$level" in
    INFO)  color="$C_GREEN" ;;
    WARN)  color="$C_YELLOW" ;;
    ERROR) color="$C_RED" ;;
    *)     color="$C_BLUE" ;;
  esac
  printf '%s [%s%-5s%s] %s\n' "$(ts)" "$color" "$level" "$C_RESET" "$*" >&2
}

log_info()  { log INFO  "$@"; }
log_warn()  { log WARN  "$@"; }
log_error() { log ERROR "$@"; }

# --- die <message> : in lỗi rồi thoát mã 1 -----------------------------------
die() {
  log_error "$@"
  exit 1
}

# --- require_cmd <cmd...> : đảm bảo các lệnh cần thiết có mặt -----------------
require_cmd() {
  local missing=0 cmd
  for cmd in "$@"; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      log_error "Thiếu lệnh bắt buộc: '$cmd'. Vui lòng cài đặt trước khi chạy."
      missing=1
    fi
  done
  [[ "$missing" -eq 0 ]] || exit 1
}

# --- ensure_dirs : tạo các thư mục dữ liệu nếu chưa có -----------------------
ensure_dirs() {
  mkdir -p "$RAW_DIR" "$STAGING_DIR" "$REJECTS_DIR" \
           "$PROCESSED_DIR" "$REPORTS_DIR" "$LOGS_DIR"
}

# --- Hằng số schema -----------------------------------------------------------
# Thứ tự cột raw / staging (pipe-delimited '|'):
#   1 timestamp  2 parcel_id  3 hub  4 status
#   5 driver     6 weight_g   7 cod_vnd  8 province
export SCHEMA_FIELDS=8
# Các trạng thái hợp lệ
export VALID_STATUSES="PICKED_UP IN_TRANSIT OUT_FOR_DELIVERY DELIVERED FAILED RETURNED"
