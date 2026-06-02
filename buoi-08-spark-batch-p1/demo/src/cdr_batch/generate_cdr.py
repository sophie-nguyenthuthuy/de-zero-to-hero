"""Sinh dữ liệu CDR lớn cho ViettelX.

Viết bằng Python thuần (không cần Spark) để nhanh và deterministic theo seed.
Output:
  data/raw_cdr_csv/ngay=YYYY-MM-DD/part-*.csv   — CDR thô, partition theo ngay
  data/subscribers.csv                          — dim thuê bao (gói cước)

Chạy:  python -m cdr_batch.generate_cdr --rows 50000 --subs 5000 --days 3
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import datetime, timedelta

from loguru import logger

from .config import CALL_TYPES, PLAN_TYPES, PROVINCES, Config

# Đầu số di động VN phổ biến (Viettel/Mobi/Vina…) — chỉ để tạo flavor.
MOBILE_PREFIXES = ["090", "091", "093", "094", "096", "097", "098", "032", "033", "034", "086"]

CSV_HEADER = [
    "cdr_id",
    "caller_msisdn",
    "callee_msisdn",
    "start_time",
    "duration_sec",
    "call_type",
    "cell_tower",
    "province",
    "bytes_used",
    "cost_vnd",
]


def _msisdn(rng: random.Random) -> str:
    """Sinh một số 09x/03x 10 chữ số."""
    return rng.choice(MOBILE_PREFIXES) + "".join(rng.choice("0123456789") for _ in range(7))


def _gen_subscribers(rng: random.Random, num_subs: int) -> list[tuple[str, str, str, str]]:
    """Sinh dim thuê bao: (msisdn, plan_type, plan_name, activated_date)."""
    subs: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()
    plan_names = {
        "prepaid": ["ST15K", "ST30K", "MIMAX", "V90"],
        "postpaid": ["BASIC60", "FLEXI120", "VIP200"],
    }
    base = datetime(2020, 1, 1)
    while len(subs) < num_subs:
        m = _msisdn(rng)
        if m in seen:
            continue
        seen.add(m)
        plan = rng.choice(PLAN_TYPES)
        name = rng.choice(plan_names[plan])
        activated = (base + timedelta(days=rng.randint(0, 2000))).strftime("%Y-%m-%d")
        subs.append((m, plan, name, activated))
    return subs


def _cost(call_type: str, duration_sec: int, bytes_used: int, rng: random.Random) -> int:
    """Mô phỏng cước (VND)."""
    if call_type == "VOICE":
        # ~1180đ/phút, làm tròn block 6s
        blocks = (duration_sec + 5) // 6
        return blocks * 118
    if call_type == "SMS":
        return 300
    # DATA: ~25đ / 1KB nhưng có gói nên rẻ hơn
    return int(bytes_used / 1024 * 5)


def generate(cfg: Config) -> None:
    rng = random.Random(cfg.seed)
    cfg.data_dir.mkdir(parents=True, exist_ok=True)

    # 1) Dim subscribers
    subs = _gen_subscribers(rng, cfg.num_subs)
    with cfg.subscribers_csv.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["msisdn", "plan_type", "plan_name", "activated_date"])
        w.writerows(subs)
    logger.info("Đã sinh {} thuê bao -> {}", len(subs), cfg.subscribers_csv)

    caller_pool = [s[0] for s in subs]  # caller luôn là thuê bao của mình

    # 2) CDR partition theo ngay
    start_day = datetime(2026, 1, 1)
    rows_per_day = cfg.num_rows // cfg.num_days
    total = 0
    for d in range(cfg.num_days):
        day = start_day + timedelta(days=d)
        ngay = day.strftime("%Y-%m-%d")
        part_dir = cfg.raw_csv_dir / f"ngay={ngay}"
        part_dir.mkdir(parents=True, exist_ok=True)
        out = part_dir / "part-0000.csv"
        n = (
            rows_per_day
            if d < cfg.num_days - 1
            else cfg.num_rows - rows_per_day * (cfg.num_days - 1)
        )
        with out.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(CSV_HEADER)
            for i in range(n):
                caller = rng.choice(caller_pool)
                callee = _msisdn(rng)
                # giờ trong ngày: lệch về giờ cao điểm để peak/offpeak có ý nghĩa
                hour = rng.choices(range(24), weights=_hour_weights())[0]
                minute = rng.randint(0, 59)
                second = rng.randint(0, 59)
                start_time = day.replace(hour=hour, minute=minute, second=second)
                call_type = rng.choices(CALL_TYPES, weights=[50, 20, 30])[0]
                if call_type == "VOICE":
                    duration = rng.randint(5, 1800)
                    bytes_used = 0
                elif call_type == "SMS":
                    duration = 0
                    bytes_used = 0
                else:  # DATA
                    duration = 0
                    bytes_used = rng.randint(50_000, 500_000_000)
                province = rng.choice(PROVINCES)
                tower = f"{province[:3].upper()}-{rng.randint(1, 200):04d}"
                cost = _cost(call_type, duration, bytes_used, rng)
                w.writerow(
                    [
                        f"C{d:02d}{i:09d}",
                        caller,
                        callee,
                        start_time.strftime("%Y-%m-%d %H:%M:%S"),
                        duration,
                        call_type,
                        tower,
                        province,
                        bytes_used,
                        cost,
                    ]
                )
                total += 1
        logger.info("ngay={} -> {} dòng ({})", ngay, n, out)

    logger.success("Tổng cộng {} CDR / {} ngày tại {}", total, cfg.num_days, cfg.raw_csv_dir)


def _hour_weights() -> list[int]:
    """Trọng số giờ: peak 8-11h & 18-21h cao hơn."""
    w = [2] * 24
    for h in range(8, 11):
        w[h] = 8
    for h in range(18, 21):
        w[h] = 9
    return w


def main() -> None:
    p = argparse.ArgumentParser(description="Sinh CDR ViettelX")
    p.add_argument("--rows", type=int, help="Tổng số dòng CDR")
    p.add_argument("--subs", type=int, help="Số thuê bao")
    p.add_argument("--days", type=int, help="Số ngày")
    p.add_argument("--seed", type=int, help="Seed")
    args = p.parse_args()

    import os

    if args.rows is not None:
        os.environ["CDR_NUM_ROWS"] = str(args.rows)
    if args.subs is not None:
        os.environ["CDR_NUM_SUBS"] = str(args.subs)
    if args.days is not None:
        os.environ["CDR_NUM_DAYS"] = str(args.days)
    if args.seed is not None:
        os.environ["CDR_SEED"] = str(args.seed)

    generate(Config())


if __name__ == "__main__":
    main()
