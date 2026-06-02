#!/usr/bin/env bash
# =====================================================================
# Đăng ký Debezium PG connector vào Kafka Connect REST API (idempotent).
# Dùng: ./connectors/register.sh
# =====================================================================
set -euo pipefail

CONNECT_URL="${CONNECT_URL:-http://localhost:8083}"
CONFIG_FILE="${CONFIG_FILE:-$(dirname "$0")/pg-source-debezium.json}"
CONNECTOR_NAME="$(grep -o '"name"[[:space:]]*:[[:space:]]*"[^"]*"' "$CONFIG_FILE" \
    | head -1 | sed -E 's/.*:[[:space:]]*"([^"]*)".*/\1/')"

echo ">> Chờ Kafka Connect sẵn sàng tại ${CONNECT_URL} ..."
for i in $(seq 1 60); do
    if curl -fsS "${CONNECT_URL}/connectors" >/dev/null 2>&1; then
        echo ">> Connect đã sẵn sàng."
        break
    fi
    if [ "$i" -eq 60 ]; then
        echo "!! Hết thời gian chờ Connect" >&2
        exit 1
    fi
    sleep 2
done

# Idempotent: nếu connector đã tồn tại -> PUT cập nhật config; nếu chưa -> POST.
if curl -fsS "${CONNECT_URL}/connectors/${CONNECTOR_NAME}" >/dev/null 2>&1; then
    echo ">> Connector '${CONNECTOR_NAME}' đã tồn tại -> cập nhật config (PUT)."
    # Tách phần .config để PUT vào endpoint /config.
    python3 -c "import json,sys; print(json.dumps(json.load(open('${CONFIG_FILE}'))['config']))" \
        | curl -fsS -X PUT \
            -H "Content-Type: application/json" \
            --data @- \
            "${CONNECT_URL}/connectors/${CONNECTOR_NAME}/config" >/dev/null
else
    echo ">> Tạo mới connector '${CONNECTOR_NAME}' (POST)."
    curl -fsS -X POST \
        -H "Content-Type: application/json" \
        --data @"${CONFIG_FILE}" \
        "${CONNECT_URL}/connectors" >/dev/null
fi

echo ">> Trạng thái connector:"
curl -fsS "${CONNECT_URL}/connectors/${CONNECTOR_NAME}/status" | python3 -m json.tool
echo ">> Xong."
