#!/usr/bin/env bash
# =============================================================================
# report.sh — render báo cáo KPI ra .txt + .csv và in summary đẹp ra stdout
# -----------------------------------------------------------------------------
# Đọc:  data/processed/*.psv (do transform.sh sinh ra)
# Ghi:  data/reports/report_<YYYY-MM-DD>.txt
#       data/reports/kpi_<bảng>_<YYYY-MM-DD>.csv  (xuất CSV cho BI/Excel)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

usage() {
  cat <<'EOF'
Sử dụng: report.sh [-h]

Đọc:  data/processed/*.psv
Ghi:  data/reports/report_<ngày>.txt  + các file CSV

  -h   Hiển thị trợ giúp.
EOF
}

while getopts ":h" opt; do
  case "$opt" in
    h) usage; exit 0 ;;
    \?) die "Tùy chọn không hợp lệ: -$OPTARG (xem -h)" ;;
  esac
done

require_cmd awk sed
ensure_dirs

KPI_SUCCESS="${PROCESSED_DIR}/kpi_success.psv"
KPI_SLA="${PROCESSED_DIR}/kpi_sla_by_hub.psv"
KPI_COD="${PROCESSED_DIR}/kpi_cod_by_province.psv"
KPI_DRIVERS="${PROCESSED_DIR}/kpi_top_drivers.psv"
KPI_STUCK="${PROCESSED_DIR}/kpi_stuck_in_transit.psv"

for f in "$KPI_SUCCESS" "$KPI_SLA" "$KPI_COD" "$KPI_DRIVERS" "$KPI_STUCK"; do
  [[ -s "$f" ]] || die "Thiếu file KPI: $f. Hãy chạy transform.sh trước."
done

DAY="$(today)"
REPORT_TXT="${REPORTS_DIR}/report_${DAY}.txt"

# --- Hàm tiện ích: lấy giá trị metric từ kpi_success.psv ----------------------
kpi_val() { awk -F'|' -v k="$1" '$1==k{print $2}' "$KPI_SUCCESS"; }

TOTAL=$(kpi_val total_parcels)
DELIVERED=$(kpi_val delivered)
FAILED=$(kpi_val failed)
RETURNED=$(kpi_val returned)
SUCCESS_RATE=$(kpi_val success_rate_pct)
STUCK_COUNT=$(( $(wc -l < "$KPI_STUCK" | tr -d ' ') - 1 ))
COD_TOTAL=$(awk -F'|' 'NR>1{s+=$3} END{print s+0}' "$KPI_COD")

# --- Định dạng số tiền VND có dấu chấm ngăn cách hàng nghìn -------------------
vnd() {
  printf '%s' "$1" | sed -E ':a;s/([0-9])([0-9]{3})($|[^0-9])/\1.\2\3/;ta'
}

# --- Hàm render bảng có khung từ một file PSV (cột phân tách '|') -------------
render_table() {
  awk -F'|' '
  {
    for (i=1;i<=NF;i++) {
      cell[NR,i]=$i
      if (length($i)>w[i]) w[i]=length($i)
    }
    if (NF>maxf) maxf=NF
    rows=NR
  }
  END {
    # dòng kẻ
    sep="+"
    for (i=1;i<=maxf;i++){ for(j=0;j<w[i]+2;j++) sep=sep"-"; sep=sep"+" }
    print sep
    for (r=1;r<=rows;r++){
      line="|"
      for (i=1;i<=maxf;i++){
        c=cell[r,i]
        pad=w[i]-length(c)
        s=" " c
        for (k=0;k<pad;k++) s=s" "
        line=line s " |"
      }
      print line
      if (r==1) print sep
    }
    print sep
  }
  ' "$1"
}

# =============================================================================
# Tạo nội dung báo cáo .txt
# =============================================================================
{
  echo "==============================================================="
  echo "        BAO CAO KPI GIAO NHAN — Cong ty GiaoNhanh"
  echo "        Ngay chay: ${DAY}    |    Sinh luc: $(ts)"
  echo "==============================================================="
  echo ""
  echo ">> TONG QUAN"
  echo "   Tong buu kien        : ${TOTAL}"
  echo "   Da giao (DELIVERED)  : ${DELIVERED}"
  echo "   That bai (FAILED)    : ${FAILED}"
  echo "   Tra hang (RETURNED)  : ${RETURNED}"
  echo "   Ket IN_TRANSIT       : ${STUCK_COUNT}"
  echo "   Ti le giao thanh cong: ${SUCCESS_RATE}%"
  echo "   Tong COD thu ho      : $(vnd "$COD_TOTAL") VND"
  echo ""
  echo ">> SLA THEO HUB (lead time = phut tu PICKED_UP -> DELIVERED)"
  render_table "$KPI_SLA"
  echo ""
  echo ">> COD THU HO THEO TINH (chi tinh don da giao)"
  render_table "$KPI_COD"
  echo ""
  echo ">> TOP TAI XE (theo so don da giao)"
  render_table "$KPI_DRIVERS"
  echo ""
  echo ">> BUU KIEN KET O IN_TRANSIT (can xu ly)"
  render_table "$KPI_STUCK"
  echo ""
  echo "==============================================================="
  echo "Het bao cao. File CSV xuat kem trong: ${REPORTS_DIR}"
  echo "==============================================================="
} > "$REPORT_TXT"

# =============================================================================
# Xuất CSV (đổi '|' -> ',') cho từng bảng KPI để nạp vào Excel/BI
# =============================================================================
psv_to_csv() {
  local src="$1" name="$2"
  local dst="${REPORTS_DIR}/kpi_${name}_${DAY}.csv"
  # Bọc field chứa dấu phẩy/khoảng trắng trong ngoặc kép cho an toàn CSV
  sed 's/|/,/g' "$src" > "$dst"
  echo "$dst"
}

CSV1=$(psv_to_csv "$KPI_SLA"     "sla_by_hub")
CSV2=$(psv_to_csv "$KPI_COD"     "cod_by_province")
CSV3=$(psv_to_csv "$KPI_DRIVERS" "top_drivers")
CSV4=$(psv_to_csv "$KPI_STUCK"   "stuck_in_transit")

# =============================================================================
# In summary đẹp ra stdout
# =============================================================================
echo ""
cat "$REPORT_TXT"
echo ""
log_info "Bao cao TXT : ${REPORT_TXT}"
log_info "CSV         : $(basename "$CSV1"), $(basename "$CSV2"), $(basename "$CSV3"), $(basename "$CSV4")"
log_info "Report hoan tat."
