#!/usr/bin/env bash
# =============================================================================
# ingest.sh — gom + validate raw logs, cách ly dòng hỏng, chuẩn hoá -> staging
# -----------------------------------------------------------------------------
# Đầu vào : data/raw/*.psv  (hoặc -f FILE để chỉ định nguồn cố định, vd sample)
# Đầu ra  : data/staging/scans.psv   (các dòng SẠCH, đã chuẩn hoá)
#           data/rejects/rejects_<ts>.psv  (các dòng HỎNG + lý do)
# Quy tắc validate:
#   - đúng 8 cột
#   - timestamp khớp 'YYYY-MM-DD HH:MM:SS' với HH<24, MM<60, SS<60
#   - status thuộc tập hợp lệ
#   - weight_g là số nguyên > 0
#   - cod_vnd là số nguyên >= 0
# Chuẩn hoá: trim khoảng trắng thừa quanh dấu '|', ép status & province về dạng
# gọn (sed), bỏ dòng trống.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

SRC_FILE=""

usage() {
  cat <<'EOF'
Sử dụng: ingest.sh [-f FILE] [-h]

  -f FILE   Đọc từ một file nguồn cụ thể (vd sample/orders_sample.psv).
            Nếu bỏ qua, sẽ gom toàn bộ data/raw/*.psv.
  -h        Hiển thị trợ giúp.

Output:
  data/staging/scans.psv          (dòng sạch)
  data/rejects/rejects_<ts>.psv   (dòng hỏng + lý do)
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

require_cmd awk sed sort wc
ensure_dirs

STAGING_FILE="${STAGING_DIR}/scans.psv"
REJECTS_FILE="${REJECTS_DIR}/rejects_$(ts_compact).psv"

# --- Xác định danh sách file nguồn -------------------------------------------
declare -a SOURCES=()
if [[ -n "$SRC_FILE" ]]; then
  [[ -f "$SRC_FILE" ]] || die "Không tìm thấy file nguồn: $SRC_FILE"
  SOURCES+=("$SRC_FILE")
else
  shopt -s nullglob
  for f in "${RAW_DIR}"/*.psv; do
    SOURCES+=("$f")
  done
  shopt -u nullglob
  [[ "${#SOURCES[@]}" -gt 0 ]] || die "Không có file raw nào trong ${RAW_DIR}. Hãy chạy generate_logs.sh trước."
fi

log_info "Ingest ${#SOURCES[@]} file nguồn -> staging..."

# --- Gộp + chuẩn hoá sơ bộ bằng sed ------------------------------------------
#   1) bỏ dòng trống
#   2) cắt khoảng trắng thừa ngay sát mỗi dấu '|'
#   sed ở đây minh hoạ text-cleaning trong pipeline thực tế.
TMP_CLEAN="$(mktemp)"
trap 'rm -f "$TMP_CLEAN"' EXIT

cat "${SOURCES[@]}" \
  | sed -E '/^[[:space:]]*$/d; s/[[:space:]]*\|[[:space:]]*/|/g' \
  > "$TMP_CLEAN"

# --- Validate bằng awk, tách sạch / hỏng -------------------------------------
# Header cho file rejects
printf '# reject_reason|original_line\n' > "$REJECTS_FILE"

awk -F'|' -v OFS='|' \
    -v valid_status=" $VALID_STATUSES " \
    -v staging="$STAGING_FILE" \
    -v rejects="$REJECTS_FILE" '
function is_int(x)      { return (x ~ /^-?[0-9]+$/) }
function reject(reason, line) {
  print "#" reason "|" line >> rejects
}
BEGIN {
  # khởi tạo file staging rỗng (ghi đè)
  printf "" > staging
}
{
  line = $0

  # 1) đúng số cột?
  if (NF != 8) { reject("WRONG_FIELD_COUNT(NF=" NF ")", line); next }

  ts_f = $1; pid = $2; hub = $3; status = $4
  drv = $5; wt = $6; cod = $7; prov = $8

  # 2) timestamp hợp lệ?
  if (ts_f !~ /^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$/) {
    reject("BAD_TIMESTAMP_FORMAT", line); next
  }
  hh = substr(ts_f, 12, 2) + 0
  mm = substr(ts_f, 15, 2) + 0
  ss = substr(ts_f, 18, 2) + 0
  if (hh > 23 || mm > 59 || ss > 59) { reject("BAD_TIMESTAMP_RANGE", line); next }

  # 3) status hợp lệ?
  if (index(valid_status, " " status " ") == 0) {
    reject("BAD_STATUS(" status ")", line); next
  }

  # 4) weight là số nguyên > 0?
  if (!is_int(wt) || wt+0 <= 0) { reject("BAD_WEIGHT(" wt ")", line); next }

  # 5) cod là số nguyên >= 0?
  if (!is_int(cod) || cod+0 < 0) { reject("BAD_COD(" cod ")", line); next }

  # OK -> ghi vào staging (đã chuẩn hoá)
  print ts_f, pid, hub, status, drv, wt, cod, prov >> staging
}
' "$TMP_CLEAN"

# Sắp xếp staging theo parcel_id rồi timestamp (ổn định cho transform/join)
if [[ -s "$STAGING_FILE" ]]; then
  sort -t'|' -k2,2 -k1,1 "$STAGING_FILE" -o "$STAGING_FILE"
fi

STAGING_LINES=$(wc -l < "$STAGING_FILE" 2>/dev/null | tr -d ' ' || echo 0)
REJECT_LINES=$(( $(wc -l < "$REJECTS_FILE" | tr -d ' ') - 1 ))   # trừ header

log_info "Dòng SẠCH  : ${STAGING_LINES} -> ${STAGING_FILE}"
if [[ "$REJECT_LINES" -gt 0 ]]; then
  log_warn "Dòng HỎNG  : ${REJECT_LINES} -> ${REJECTS_FILE}"
else
  log_info "Dòng HỎNG  : 0"
  rm -f "$REJECTS_FILE"
fi

log_info "Ingest hoàn tất."
