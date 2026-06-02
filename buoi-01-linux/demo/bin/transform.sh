#!/usr/bin/env bash
# =============================================================================
# transform.sh — tính KPI từ data/staging/scans.psv bằng awk/sed/sort/uniq/cut
# -----------------------------------------------------------------------------
# Sinh ra các file KPI trung gian trong data/processed/:
#   parcel_final.psv          parcel_id|final_status|hub|province|driver_last|weight_g|cod_vnd|first_ts|last_ts
#   kpi_success.psv           metric|value          (tổng quan, tỉ lệ giao thành công)
#   kpi_sla_by_hub.psv        hub|total|delivered|success_rate_pct|avg_lead_minutes
#   kpi_cod_by_province.psv   province|delivered_parcels|cod_total_vnd
#   kpi_top_drivers.psv       driver|delivered_count
#   kpi_stuck_in_transit.psv  parcel_id|hub|province|last_ts
# Minh hoạ: associative array group-by, field math (lead time), ratio, sort|uniq -c.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

usage() {
  cat <<'EOF'
Sử dụng: transform.sh [-h]

Đọc:  data/staging/scans.psv
Ghi:  data/processed/*.psv  (các bảng KPI)

  -h   Hiển thị trợ giúp.
EOF
}

while getopts ":h" opt; do
  case "$opt" in
    h) usage; exit 0 ;;
    \?) die "Tùy chọn không hợp lệ: -$OPTARG (xem -h)" ;;
  esac
done

require_cmd awk sed sort uniq cut
ensure_dirs

STAGING_FILE="${STAGING_DIR}/scans.psv"
[[ -s "$STAGING_FILE" ]] || die "Không có dữ liệu staging ($STAGING_FILE). Hãy chạy ingest.sh trước."

PARCEL_FINAL="${PROCESSED_DIR}/parcel_final.psv"
KPI_SUCCESS="${PROCESSED_DIR}/kpi_success.psv"
KPI_SLA="${PROCESSED_DIR}/kpi_sla_by_hub.psv"
KPI_COD="${PROCESSED_DIR}/kpi_cod_by_province.psv"
KPI_DRIVERS="${PROCESSED_DIR}/kpi_top_drivers.psv"
KPI_STUCK="${PROCESSED_DIR}/kpi_stuck_in_transit.psv"

log_info "Transform: tổng hợp trạng thái cuối theo từng bưu kiện..."

# -----------------------------------------------------------------------------
# BƯỚC 1: Rút gọn nhiều dòng-scan -> 1 dòng/bưu kiện (trạng thái MỚI NHẤT).
# staging đã sort theo parcel_id, timestamp => dòng cuối mỗi parcel là mới nhất.
# Dùng associative array để giữ: ts đầu, ts cuối, trạng thái cuối, tài xế cuối...
# epoch() biến 'YYYY-MM-DD HH:MM:SS' thành giây để tính lead time (field math).
# -----------------------------------------------------------------------------
awk -F'|' -v OFS='|' '
function epoch(s,   d, t, Y, Mo, D, H, Mi, S, days, mdays, i) {
  d = substr(s,1,10); t = substr(s,12,8)
  Y = substr(d,1,4)+0; Mo = substr(d,6,2)+0; D = substr(d,9,2)+0
  H = substr(t,1,2)+0; Mi = substr(t,4,2)+0; S = substr(t,7,2)+0
  # số ngày từ mốc giả định 0000-01-01 (đủ dùng cho phép trừ trong cùng dataset)
  split("31 28 31 30 31 30 31 31 30 31 30 31", mdays, " ")
  days = Y*365 + int(Y/4)
  for (i=1; i<Mo; i++) days += mdays[i]
  days += (D-1)
  return ((days*24 + H)*60 + Mi)*60 + S
}
{
  ts=$1; pid=$2; hub=$3; status=$4; drv=$5; wt=$6; cod=$7; prov=$8
  e = epoch(ts)
  if (!(pid in seen)) {
    seen[pid]=1
    first_ts[pid]=ts; first_e[pid]=e
    hub_of[pid]=hub; prov_of[pid]=prov
  }
  # luôn cập nhật "mới nhất" (staging đã sort tăng dần theo ts)
  last_ts[pid]=ts; last_e[pid]=e
  final_status[pid]=status
  last_driver[pid]=drv
  weight_of[pid]=wt
  # COD ghi nhận khi DELIVERED
  if (status=="DELIVERED") cod_of[pid]=cod
}
END {
  for (p in seen) {
    c = (p in cod_of) ? cod_of[p] : 0
    print p, final_status[p], hub_of[p], prov_of[p], last_driver[p], \
          weight_of[p], c, first_ts[p], last_ts[p]
  }
}
' "$STAGING_FILE" | sort -t'|' -k1,1 > "$PARCEL_FINAL"

TOTAL_PARCELS=$(wc -l < "$PARCEL_FINAL" | tr -d ' ')
log_info "Tổng số bưu kiện duy nhất: ${TOTAL_PARCELS}"

# -----------------------------------------------------------------------------
# BƯỚC 2: KPI tổng quan — tỉ lệ giao thành công (DELIVERED / tổng).
# -----------------------------------------------------------------------------
awk -F'|' -v OFS='|' '
{
  total++
  cnt[$2]++
}
END {
  d = (("DELIVERED" in cnt) ? cnt["DELIVERED"] : 0)
  f = (("FAILED" in cnt) ? cnt["FAILED"] : 0)
  r = (("RETURNED" in cnt) ? cnt["RETURNED"] : 0)
  rate = (total>0) ? (d/total*100) : 0
  print "total_parcels", total
  print "delivered", d
  print "failed", f
  print "returned", r
  printf "success_rate_pct|%.1f\n", rate
}
' "$PARCEL_FINAL" > "$KPI_SUCCESS"

# -----------------------------------------------------------------------------
# BƯỚC 3: SLA theo hub — group-by hub: tổng, đã giao, tỉ lệ %, lead time TB (phút).
# lead time = (last_e - first_e)/60, chỉ tính cho bưu kiện đã DELIVERED.
# Cần epoch lại từ parcel_final (có first_ts & last_ts).
# -----------------------------------------------------------------------------
{
  echo "hub|total|delivered|success_rate_pct|avg_lead_minutes"
  awk -F'|' '
  function epoch(s,   d, t, Y, Mo, D, H, Mi, S, days, mdays, i) {
    d = substr(s,1,10); t = substr(s,12,8)
    Y = substr(d,1,4)+0; Mo = substr(d,6,2)+0; D = substr(d,9,2)+0
    H = substr(t,1,2)+0; Mi = substr(t,4,2)+0; S = substr(t,7,2)+0
    split("31 28 31 30 31 30 31 31 30 31 30 31", mdays, " ")
    days = Y*365 + int(Y/4)
    for (i=1; i<Mo; i++) days += mdays[i]
    days += (D-1)
    return ((days*24 + H)*60 + Mi)*60 + S
  }
  {
    hub=$3; status=$2; first=$8; last=$9
    total[hub]++
    if (status=="DELIVERED") {
      deliv[hub]++
      lead = (epoch(last) - epoch(first)) / 60.0
      lead_sum[hub] += lead
    }
  }
  END {
    for (h in total) {
      d = (h in deliv) ? deliv[h] : 0
      rate = (total[h]>0) ? (d/total[h]*100) : 0
      avg = (d>0) ? (lead_sum[h]/d) : 0
      printf "%s|%d|%d|%.1f|%.1f\n", h, total[h], d, rate, avg
    }
  }
  ' "$PARCEL_FINAL" | sort -t'|' -k1,1
} > "$KPI_SLA"

# -----------------------------------------------------------------------------
# BƯỚC 4: COD thu hộ theo tỉnh — chỉ cộng COD của bưu kiện DELIVERED.
# -----------------------------------------------------------------------------
{
  echo "province|delivered_parcels|cod_total_vnd"
  awk -F'|' '
  $2=="DELIVERED" {
    prov=$4
    cnt[prov]++
    cod[prov]+=$7
  }
  END {
    for (p in cnt) printf "%s|%d|%d\n", p, cnt[p], cod[p]
  }
  ' "$PARCEL_FINAL" | sort -t'|' -k3,3nr
} > "$KPI_COD"

# -----------------------------------------------------------------------------
# BƯỚC 5: Top tài xế theo số đơn DELIVERED.
# Minh hoạ pipeline cổ điển: cut | grep | sort | uniq -c | sort -nr.
# Lấy cột driver_last (cột 5) của các dòng DELIVERED (cột 2).
# -----------------------------------------------------------------------------
{
  echo "driver|delivered_count"
  awk -F'|' '$2=="DELIVERED"{print $5}' "$PARCEL_FINAL" \
    | sort \
    | uniq -c \
    | sort -nr \
    | sed -E 's/^[[:space:]]*([0-9]+)[[:space:]]+(.*)$/\2|\1/'
} > "$KPI_DRIVERS"

# -----------------------------------------------------------------------------
# BƯỚC 6: Bưu kiện kẹt ở IN_TRANSIT (trạng thái cuối == IN_TRANSIT).
# -----------------------------------------------------------------------------
{
  echo "parcel_id|hub|province|last_ts"
  awk -F'|' -v OFS='|' '$2=="IN_TRANSIT"{print $1,$3,$4,$9}' "$PARCEL_FINAL" \
    | sort -t'|' -k1,1
} > "$KPI_STUCK"

log_info "KPI đã ghi vào: ${PROCESSED_DIR}/"
log_info "  - $(basename "$KPI_SUCCESS"), $(basename "$KPI_SLA"), $(basename "$KPI_COD"),"
log_info "    $(basename "$KPI_DRIVERS"), $(basename "$KPI_STUCK")"
log_info "Transform hoàn tất."
