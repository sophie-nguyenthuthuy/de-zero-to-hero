#!/usr/bin/env bash
# =============================================================================
# pipeline.sh — orchestrator: ingest -> transform -> report
# -----------------------------------------------------------------------------
# Ghi log từng lần chạy ra logs/pipeline_<ts>.log, trả exit code đúng:
#   0  thành công
#   1  lỗi tham số / môi trường
#   2  lỗi ở bước ingest
#   3  lỗi ở bước transform
#   4  lỗi ở bước report
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=bin/lib/common.sh
source "${SCRIPT_DIR}/bin/lib/common.sh"

SRC_FILE=""

usage() {
  cat <<'EOF'
Sử dụng: pipeline.sh [-f FILE] [-h]

Chạy toàn bộ pipeline GiaoNhanh: ingest -> transform -> report.

  -f FILE   Nguồn dữ liệu cố định (vd sample/orders_sample.psv).
            Bỏ qua để gom toàn bộ data/raw/*.psv.
  -h        Hiển thị trợ giúp.

Exit codes: 0 OK | 1 env | 2 ingest | 3 transform | 4 report
EOF
}

while getopts ":f:h" opt; do
  case "$opt" in
    f) SRC_FILE="$OPTARG" ;;
    h) usage; exit 0 ;;
    \?) die "Tùy chọn không hợp lệ: -$OPTARG (xem -h)" ;;
    :)  die "Tùy chọn -$OPTARG cần tham số (xem -h)" ;;
  esac
done

require_cmd awk sed sort uniq cut date tee
ensure_dirs

RUN_LOG="${LOGS_DIR}/pipeline_$(ts_compact).log"
log_info "Khoi dong pipeline. Log: ${RUN_LOG}"

# Ghi đồng thời ra log file (tee). Dùng exec để mọi log/stderr về sau đều vào log.
exec > >(tee -a "$RUN_LOG") 2>&1

START_TS=$(date +%s)
log_info "===== PIPELINE BAT DAU $(ts) ====="

INGEST_ARGS=()
[[ -n "$SRC_FILE" ]] && INGEST_ARGS+=(-f "$SRC_FILE")

# --- Bước 1: INGEST ----------------------------------------------------------
log_info "[1/3] INGEST..."
if ! "${SCRIPT_DIR}/bin/ingest.sh" ${INGEST_ARGS[@]+"${INGEST_ARGS[@]}"}; then
  log_error "Ingest that bai."
  exit 2
fi

# --- Bước 2: TRANSFORM -------------------------------------------------------
log_info "[2/3] TRANSFORM..."
if ! "${SCRIPT_DIR}/bin/transform.sh"; then
  log_error "Transform that bai."
  exit 3
fi

# --- Bước 3: REPORT ----------------------------------------------------------
log_info "[3/3] REPORT..."
if ! "${SCRIPT_DIR}/bin/report.sh"; then
  log_error "Report that bai."
  exit 4
fi

END_TS=$(date +%s)
log_info "===== PIPELINE HOAN TAT trong $(( END_TS - START_TS ))s ====="
exit 0
