#!/usr/bin/env bash
# =============================================================================
# generate_logs.sh — sinh log scan giả lập cho nhiều hub trong N ngày
# -----------------------------------------------------------------------------
# Mỗi dòng raw (pipe-delimited '|'):
#   timestamp|parcel_id|hub|status|driver|weight_g|cod_vnd|province
# Cố tình chèn vài dòng HỎNG (sai số cột, timestamp lỗi, weight âm) để minh hoạ
# bước validate/quarantine trong ingest.sh.
# Output: data/raw/scan_<YYYYMMDD>.psv
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

DAYS=3
SEED=42

usage() {
  cat <<'EOF'
Sử dụng: generate_logs.sh [-d SỐ_NGÀY] [-s SEED] [-h]

  -d SỐ_NGÀY   Số ngày log cần sinh (mặc định 3)
  -s SEED      Seed cho RANDOM để tái lập (mặc định 42)
  -h           Hiển thị trợ giúp này

Ví dụ:
  bin/generate_logs.sh -d 5 -s 7
EOF
}

while getopts ":d:s:h" opt; do
  case "$opt" in
    d) DAYS="$OPTARG" ;;
    s) SEED="$OPTARG" ;;
    h) usage; exit 0 ;;
    \?) die "Tùy chọn không hợp lệ: -$OPTARG (xem -h)" ;;
    :)  die "Tùy chọn -$OPTARG cần tham số (xem -h)" ;;
  esac
done

[[ "$DAYS" =~ ^[0-9]+$ && "$DAYS" -ge 1 ]] || die "SỐ_NGÀY phải là số nguyên >= 1"

require_cmd awk date mkdir
ensure_dirs

RANDOM="$SEED"

# --- Dữ liệu danh mục ---------------------------------------------------------
HUBS=("HUB_HCM_Q1:TP.HCM" "HUB_HN_CG:Ha Noi" "HUB_DN_HC:Da Nang" "HUB_CT_NK:Can Tho")
DRIVERS=("Nguyen Van An" "Tran Thi Binh" "Le Van Cuong" "Pham Thi Dung" \
         "Hoang Van Em" "Vo Thi Hoa" "Dang Van Khoa" "Bui Thi Lan")
# Luồng trạng thái "đời thực" của một bưu kiện
FLOW=("PICKED_UP" "IN_TRANSIT" "OUT_FOR_DELIVERY" "DELIVERED")

rnd() { # rnd <max> -> số ngẫu nhiên 0..max-1
  echo $(( RANDOM % $1 ))
}

pad4() { printf '%04d' "$1"; }

gen_day() {
  local day_offset="$1"
  local day_str out_file parcel_seq=1
  # macOS date không có -d; dùng -v. Linux dùng -d. Thử cả hai.
  if date -v-1d >/dev/null 2>&1; then
    day_str="$(date -v-"${day_offset}"d '+%Y-%m-%d')"
  else
    day_str="$(date -d "-${day_offset} day" '+%Y-%m-%d')"
  fi
  local compact="${day_str//-/}"
  out_file="${RAW_DIR}/scan_${compact}.psv"
  : > "$out_file"

  local num_parcels=$(( 18 + $(rnd 10) ))
  local p
  for (( p=1; p<=num_parcels; p++ )); do
    local pid hub_entry hub province driver weight cod n_steps s status hh mm ss
    pid="GN$(pad4 "$parcel_seq")"; parcel_seq=$(( parcel_seq + 1 ))
    hub_entry="${HUBS[$(rnd ${#HUBS[@]})]}"
    hub="${hub_entry%%:*}"
    province="${hub_entry##*:}"
    weight=$(( 200 + $(rnd 4800) ))   # 200..4999 gram

    # Quyết định kết cục: phần lớn DELIVERED, số ít FAILED/RETURNED/kẹt
    local outcome=$(rnd 10)
    n_steps=4
    local final_status="DELIVERED"
    if   [[ "$outcome" -lt 1 ]]; then final_status="FAILED";     n_steps=4
    elif [[ "$outcome" -lt 2 ]]; then final_status="RETURNED";   n_steps=4
    elif [[ "$outcome" -lt 3 ]]; then final_status="IN_TRANSIT"; n_steps=2  # kẹt
    fi

    hh=6
    for (( s=0; s<n_steps; s++ )); do
      if [[ "$s" -lt 3 ]]; then
        status="${FLOW[$s]}"
      else
        status="$final_status"
      fi
      # Tài xế: chặng giao cuối có thể khác tài xế nhặt hàng
      if [[ "$s" -ge 2 ]]; then
        driver="${DRIVERS[$(rnd ${#DRIVERS[@]})]}"
      else
        driver="${DRIVERS[$(rnd ${#DRIVERS[@]})]}"
      fi
      hh=$(( hh + 2 + $(rnd 3) ))
      [[ "$hh" -gt 23 ]] && hh=23
      mm=$(rnd 60); ss=$(rnd 60)
      # COD chỉ ghi nhận tại bước DELIVERED
      cod=0
      if [[ "$status" == "DELIVERED" ]]; then
        cod=$(( (1 + $(rnd 8)) * 5000 + $(rnd 10) * 1000 ))
      fi
      printf '%s %02d:%02d:%02d|%s|%s|%s|%s|%d|%d|%s\n' \
        "$day_str" "$hh" "$mm" "$ss" \
        "$pid" "$hub" "$status" "$driver" "$weight" "$cod" "$province" \
        >> "$out_file"
    done
  done

  # --- Chèn vài dòng HỎNG để minh hoạ validate -------------------------------
  {
    echo "${day_str} 25:99:99|GN9001|HUB_HCM_Q1|DELIVERED|Loi Timestamp|1000|50000|TP.HCM"  # giờ sai
    echo "${day_str} 08:00:00|GN9002|HUB_HN_CG|FLYING|Loi Status|1000|0|Ha Noi"             # status lạ
    echo "${day_str} 08:00:00|GN9003|HUB_DN_HC|DELIVERED|Loi Thieu Cot|1000|0"              # thiếu cột
    echo "${day_str} 08:00:00|GN9004|HUB_CT_NK|PICKED_UP|Loi Weight Am|-500|0|Can Tho"      # weight âm
  } >> "$out_file"

  log_info "Đã sinh $(wc -l < "$out_file" | tr -d ' ') dòng -> ${out_file}"
}

log_info "Bắt đầu sinh log cho ${DAYS} ngày (seed=${SEED})..."
for (( d=0; d<DAYS; d++ )); do
  gen_day "$d"
done
log_info "Hoàn tất. Raw logs nằm trong: ${RAW_DIR}"
