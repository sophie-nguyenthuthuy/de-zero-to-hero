"""Dịch vụ ingest công-tơ điện ĐiệnLực.

Đọc bản ghi chỉ số công-tơ (CSV / list dict), CHUẨN HÓA + VALIDATE bằng
hàm thuần (pure functions, dễ unit-test), rồi ghi vào Postgres marts.

Tách rõ:
  - Hàm thuần `transform_reading` / `transform_batch`: không I/O, test chính xác.
  - Phần I/O (đọc CSV, ghi Postgres): chỉ chạy khi __main__.
"""

from __future__ import annotations

import csv
import io
import os
import sys
from datetime import datetime, timezone
from typing import Iterable

# Danh sách tỉnh/thành hợp lệ (rút gọn cho demo).
VALID_TINH = {
    "Hà Nội",
    "Hồ Chí Minh",
    "Đà Nẵng",
    "Hải Phòng",
    "Cần Thơ",
    "Bình Dương",
    "Đồng Nai",
    "Khánh Hòa",
    "Nghệ An",
    "Lâm Đồng",
}


class ValidationError(ValueError):
    """Lỗi dữ liệu công-tơ không hợp lệ."""


def normalize_meter_id(raw: str) -> str:
    """Chuẩn hóa meter_id: bỏ khoảng trắng, viết HOA."""
    if raw is None:
        raise ValidationError("meter_id rỗng")
    mid = str(raw).strip().upper()
    if not mid:
        raise ValidationError("meter_id rỗng")
    return mid


def parse_kwh(raw) -> float:
    """Ép kWh về float, làm tròn 2 chữ số, chặn số âm."""
    try:
        value = round(float(raw), 2)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"kwh không phải số: {raw!r}") from exc
    if value < 0:
        raise ValidationError(f"kwh âm không hợp lệ: {value}")
    return value


def parse_timestamp(raw: str) -> str:
    """Chuẩn hóa timestamp về ISO-8601 UTC.

    Chấp nhận ISO có/không hậu tố Z. Trả chuỗi ISO chuẩn (kết thúc +00:00).
    """
    if not raw:
        raise ValidationError("timestamp rỗng")
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(f"timestamp sai định dạng: {raw!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def transform_reading(row: dict) -> dict:
    """Hàm THUẦN: chuẩn hóa + validate một bản ghi công-tơ.

    Đầu vào: dict có meter_id, customer, tinh, kwh, timestamp.
    Đầu ra: dict đã chuẩn hóa, sẵn sàng ghi marts.
    """
    tinh = str(row.get("tinh", "")).strip()
    if tinh not in VALID_TINH:
        raise ValidationError(f"tỉnh không hợp lệ: {tinh!r}")

    customer = str(row.get("customer", "")).strip()
    if not customer:
        raise ValidationError("customer rỗng")

    return {
        "meter_id": normalize_meter_id(row.get("meter_id")),
        "customer": customer,
        "tinh": tinh,
        "kwh": parse_kwh(row.get("kwh")),
        "reading_ts": parse_timestamp(row.get("timestamp")),
    }


def transform_batch(rows: Iterable[dict]) -> tuple[list[dict], list[dict]]:
    """Hàm THUẦN: xử lý cả mẻ, tách bản ghi hợp lệ và bản ghi lỗi.

    Trả về (valid, errors). Mỗi error gồm row gốc + lý do.
    Khử trùng theo (meter_id, reading_ts) — giữ idempotent.
    """
    valid: list[dict] = []
    errors: list[dict] = []
    seen: set[tuple[str, str]] = set()

    for row in rows:
        try:
            clean = transform_reading(row)
        except ValidationError as exc:
            errors.append({"row": row, "reason": str(exc)})
            continue
        key = (clean["meter_id"], clean["reading_ts"])
        if key in seen:
            continue  # bỏ trùng trong cùng mẻ
        seen.add(key)
        valid.append(clean)

    return valid, errors


def read_csv(text: str) -> list[dict]:
    """Đọc CSV (thuần, từ chuỗi) -> list dict."""
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def summarize_by_tinh(valid: list[dict]) -> dict[str, float]:
    """Hàm THUẦN: tổng kWh theo tỉnh (cho mart consumption_by_tinh)."""
    out: dict[str, float] = {}
    for r in valid:
        out[r["tinh"]] = round(out.get(r["tinh"], 0.0) + r["kwh"], 2)
    return out


# --------------------------------------------------------------------------
# Phần I/O — chỉ chạy khi thực thi trực tiếp trong container.
# --------------------------------------------------------------------------
def _write_postgres(valid: list[dict]) -> int:  # pragma: no cover
    """Ghi bản ghi hợp lệ vào Postgres marts (idempotent UPSERT)."""
    import psycopg2  # import trễ để unit-test không cần driver
    from psycopg2.extras import execute_values

    dsn = (
        f"host={os.environ.get('PG_HOST', 'localhost')} "
        f"port={os.environ.get('PG_PORT', '5432')} "
        f"dbname={os.environ.get('PG_DB', 'dienluc_marts')} "
        f"user={os.environ.get('PG_USER', 'dienluc')} "
        f"password={os.environ.get('PG_PASSWORD', '')}"
    )
    rows = [
        (r["meter_id"], r["customer"], r["tinh"], r["kwh"], r["reading_ts"])
        for r in valid
    ]
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        execute_values(
            cur,
            """
            INSERT INTO marts.meter_readings
                (meter_id, customer, tinh, kwh, reading_ts)
            VALUES %s
            ON CONFLICT (meter_id, reading_ts) DO NOTHING
            """,
            rows,
        )
    return len(rows)


def main(argv: list[str]) -> int:  # pragma: no cover
    """Điểm vào: đọc CSV từ stdin hoặc file, transform, ghi marts."""
    if len(argv) > 1:
        with open(argv[1], encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = sys.stdin.read()

    rows = read_csv(text)
    valid, errors = transform_batch(rows)
    print(f"[ingest] hợp lệ={len(valid)} lỗi={len(errors)}")
    if errors:
        for e in errors[:5]:
            print(f"  - LỖI: {e['reason']}")

    if os.environ.get("PG_HOST"):
        written = _write_postgres(valid)
        print(f"[ingest] đã ghi {written} bản ghi vào Postgres marts")
    else:
        print("[ingest] PG_HOST chưa đặt -> bỏ qua ghi DB (dry-run)")

    return 0 if not errors else 0  # lỗi từng dòng không làm fail cả mẻ


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv))
