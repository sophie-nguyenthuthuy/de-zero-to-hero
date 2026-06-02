#!/usr/bin/env bash
# =============================================================================
# test_pipeline.sh — self-check PASS/FAIL trên dataset cố định sample/
# -----------------------------------------------------------------------------
# Chạy pipeline trên sample/orders_sample.psv (deterministic) rồi assert các
# KPI số học cụ thể. Thoát 1 nếu bất kỳ assert nào FAIL.
#
# Dataset sample có 10 buu kien (GN0001..GN0010) + 4 dong HONG cố tình.
# Ket qua mong doi (tính tay):
#   total=10, delivered=6, failed=1, returned=1, success_rate=60.0%
#   stuck IN_TRANSIT = 2 (GN0004, GN0009)
#   COD: TP.HCM=455000, Ha Noi=320000, Da Nang=130000 ; tong=905000
#   SLA HUB_HCM_Q1: total=4 delivered=3 ; HUB_HN_CG: 3/1 ; HUB_DN_HC: 3/2
#   rejects = 4
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEMO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# shellcheck source=../bin/lib/common.sh
source "${DEMO_ROOT}/bin/lib/common.sh"

SAMPLE="${DEMO_ROOT}/sample/orders_sample.psv"

PASS=0
FAIL=0

ok()   { printf '  %s[PASS]%s %s\n' "$C_GREEN" "$C_RESET" "$1"; PASS=$(( PASS+1 )); }
no()   { printf '  %s[FAIL]%s %s\n' "$C_RED"   "$C_RESET" "$1"; FAIL=$(( FAIL+1 )); }

# assert_eq <mô tả> <thực tế> <kỳ vọng>
assert_eq() {
  local desc="$1" actual="$2" expect="$3"
  if [[ "$actual" == "$expect" ]]; then
    ok "$desc (=$actual)"
  else
    no "$desc — ky vong '$expect' nhung nhan '$actual'"
  fi
}

# assert_file <mô tả> <path>
assert_file() {
  if [[ -s "$2" ]]; then ok "$1"; else no "$1 — thieu/rong: $2"; fi
}

echo "==============================================================="
echo "  TEST PIPELINE GIAONHANH (dataset co dinh: sample/)"
echo "==============================================================="

[[ -s "$SAMPLE" ]] || die "Khong tim thay sample: $SAMPLE"

# --- Dọn sạch & chạy pipeline trên sample ------------------------------------
log_info "Don du lieu cu va chay pipeline tren sample..."
rm -rf "$STAGING_DIR" "$REJECTS_DIR" "$PROCESSED_DIR" "$REPORTS_DIR"
ensure_dirs

# Chạy từng bước trực tiếp để test riêng từng tầng (im lặng bớt log).
"${DEMO_ROOT}/bin/ingest.sh"    -f "$SAMPLE"  >/dev/null 2>&1
"${DEMO_ROOT}/bin/transform.sh"               >/dev/null 2>&1
"${DEMO_ROOT}/bin/report.sh"                  >/dev/null 2>&1

PARCEL_FINAL="${PROCESSED_DIR}/parcel_final.psv"
KPI_SUCCESS="${PROCESSED_DIR}/kpi_success.psv"
KPI_SLA="${PROCESSED_DIR}/kpi_sla_by_hub.psv"
KPI_COD="${PROCESSED_DIR}/kpi_cod_by_province.psv"
KPI_DRIVERS="${PROCESSED_DIR}/kpi_top_drivers.psv"
KPI_STUCK="${PROCESSED_DIR}/kpi_stuck_in_transit.psv"

echo ""
echo ">> 1) Kiem tra file dau ra ton tai"
assert_file "staging scans.psv" "${STAGING_DIR}/scans.psv"
assert_file "parcel_final.psv"  "$PARCEL_FINAL"
assert_file "kpi_success.psv"   "$KPI_SUCCESS"
assert_file "kpi_sla_by_hub.psv" "$KPI_SLA"
assert_file "kpi_cod_by_province.psv" "$KPI_COD"
assert_file "kpi_top_drivers.psv" "$KPI_DRIVERS"
assert_file "kpi_stuck_in_transit.psv" "$KPI_STUCK"

echo ""
echo ">> 2) Kiem tra schema staging (8 cot moi dong)"
BAD_NF=$(awk -F'|' 'NF!=8{c++} END{print c+0}' "${STAGING_DIR}/scans.psv")
assert_eq "moi dong staging co dung 8 cot" "$BAD_NF" "0"

echo ""
echo ">> 3) Kiem tra so dong staging (36 dong scan sach)"
STAGING_N=$(wc -l < "${STAGING_DIR}/scans.psv" | tr -d ' ')
assert_eq "so dong staging" "$STAGING_N" "36"

echo ""
echo ">> 4) Kiem tra rejects (4 dong hong bi cach ly)"
REJ_FILE=$(ls -t "${REJECTS_DIR}"/rejects_*.psv 2>/dev/null | head -1 || true)
if [[ -n "$REJ_FILE" ]]; then
  REJ_N=$(( $(wc -l < "$REJ_FILE" | tr -d ' ') - 1 ))   # trừ header
  assert_eq "so dong reject" "$REJ_N" "4"
else
  no "khong tao duoc file rejects"
fi

echo ""
echo ">> 5) Kiem tra so buu kien duy nhat = 10"
PARCEL_N=$(wc -l < "$PARCEL_FINAL" | tr -d ' ')
assert_eq "so buu kien duy nhat" "$PARCEL_N" "10"

echo ""
echo ">> 6) KPI tong quan"
val() { awk -F'|' -v k="$1" '$1==k{print $2}' "$KPI_SUCCESS"; }
assert_eq "total_parcels"     "$(val total_parcels)"   "10"
assert_eq "delivered"         "$(val delivered)"       "6"
assert_eq "failed"            "$(val failed)"          "1"
assert_eq "returned"          "$(val returned)"        "1"
assert_eq "success_rate_pct"  "$(val success_rate_pct)" "60.0"

echo ""
echo ">> 7) Buu kien ket IN_TRANSIT = 2 (GN0004, GN0009)"
STUCK_N=$(( $(wc -l < "$KPI_STUCK" | tr -d ' ') - 1 ))
assert_eq "so buu kien ket IN_TRANSIT" "$STUCK_N" "2"
STUCK_IDS=$(awk -F'|' 'NR>1{print $1}' "$KPI_STUCK" | sort | tr '\n' ',' | sed 's/,$//')
assert_eq "danh sach buu kien ket" "$STUCK_IDS" "GN0004,GN0009"

echo ""
echo ">> 8) COD thu ho theo tinh"
cod_prov() { awk -F'|' -v p="$1" 'NR>1 && $1==p{print $3}' "$KPI_COD"; }
assert_eq "COD TP.HCM"  "$(cod_prov 'TP.HCM')"  "455000"
assert_eq "COD Ha Noi"  "$(cod_prov 'Ha Noi')"  "320000"
assert_eq "COD Da Nang" "$(cod_prov 'Da Nang')" "130000"
COD_TOTAL=$(awk -F'|' 'NR>1{s+=$3} END{print s+0}' "$KPI_COD")
assert_eq "Tong COD" "$COD_TOTAL" "905000"

echo ""
echo ">> 9) SLA theo hub (total|delivered)"
sla_field() { awk -F'|' -v h="$1" -v c="$2" 'NR>1 && $1==h{print $c}' "$KPI_SLA"; }
assert_eq "HUB_HCM_Q1 total"     "$(sla_field HUB_HCM_Q1 2)" "4"
assert_eq "HUB_HCM_Q1 delivered" "$(sla_field HUB_HCM_Q1 3)" "3"
assert_eq "HUB_HN_CG total"      "$(sla_field HUB_HN_CG 2)"  "3"
assert_eq "HUB_HN_CG delivered"  "$(sla_field HUB_HN_CG 3)"  "1"
assert_eq "HUB_DN_HC total"      "$(sla_field HUB_DN_HC 2)"  "3"
assert_eq "HUB_DN_HC delivered"  "$(sla_field HUB_DN_HC 3)"  "2"

echo ""
echo ">> 10) Top tai xe theo so don da giao"
drv_cnt() { awk -F'|' -v d="$1" 'NR>1 && $1==d{print $2}' "$KPI_DRIVERS"; }
assert_eq "Vo Thi Hoa delivered"   "$(drv_cnt 'Vo Thi Hoa')"   "2"
assert_eq "Tran Thi Binh delivered" "$(drv_cnt 'Tran Thi Binh')" "2"
assert_eq "Le Van Cuong delivered" "$(drv_cnt 'Le Van Cuong')" "1"

echo ""
echo "==============================================================="
printf "  KET QUA: %s%d PASS%s / %s%d FAIL%s\n" \
  "$C_GREEN" "$PASS" "$C_RESET" "$C_RED" "$FAIL" "$C_RESET"
echo "==============================================================="

if [[ "$FAIL" -gt 0 ]]; then
  exit 1
fi
exit 0
