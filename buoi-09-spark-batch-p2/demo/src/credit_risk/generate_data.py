"""Sinh dữ liệu giả lập ngân hàng số (deterministic theo seed).

Bảng:
- customers     : KYC kiểu VN (CCCD, tỉnh/thành, nghề nghiệp, thu nhập VND)
- accounts      : tài khoản gắn với khách
- transactions  : LỚN, CÓ SKEW — vài khách VIP chiếm phần lớn giao dịch
                  (đây chính là "hot key" để minh hoạ salting trong join_pipeline)
- loans         : khoản vay (số tiền VND, kỳ hạn, trạng thái)
- credit_bureau : điểm tín dụng từ "trung tâm thông tin tín dụng"

Ghi ra parquet để các bước feature đọc lại (mô phỏng kiến trúc bronze->silver).
"""

from __future__ import annotations

import numpy as np
from loguru import logger
from pyspark.sql import SparkSession
from pyspark.sql import types as T

from .config import Config

PROVINCES = [
    "Ha Noi",
    "Ho Chi Minh",
    "Da Nang",
    "Hai Phong",
    "Can Tho",
    "Binh Duong",
    "Dong Nai",
    "Khanh Hoa",
    "Nghe An",
    "Thanh Hoa",
]
OCCUPATIONS = ["cong_nhan", "nhan_vien_vp", "kinh_doanh", "giao_vien", "ky_su", "tu_do"]
TXN_TYPES = ["deposit", "withdrawal", "transfer", "loan_repayment"]
LOAN_STATUS = ["current", "late", "default", "closed"]


def _customers(rng: np.random.Generator, n: int) -> list[tuple]:
    rows = []
    for i in range(n):
        cid = i + 1
        cccd = f"0{rng.integers(10**11, 10**12 - 1)}"  # 12 chữ số
        province = PROVINCES[int(rng.integers(0, len(PROVINCES)))]
        occ = OCCUPATIONS[int(rng.integers(0, len(OCCUPATIONS)))]
        age = int(rng.integers(20, 65))
        # thu nhập VND/tháng, lệch phải (log-normal)
        income = int(np.clip(rng.lognormal(mean=16.3, sigma=0.5), 5_000_000, 200_000_000))
        rows.append((cid, f"KH{cid:06d}", cccd, province, occ, age, income))
    return rows


def _accounts(rng: np.random.Generator, n_customers: int) -> list[tuple]:
    rows = []
    aid = 0
    for cid in range(1, n_customers + 1):
        # mỗi khách 1-2 tài khoản
        for _ in range(int(rng.integers(1, 3))):
            aid += 1
            opening_balance = int(np.clip(rng.lognormal(15.5, 0.8), 0, 5_000_000_000))
            rows.append(
                (aid, cid, "savings" if rng.random() < 0.6 else "checking", opening_balance)
            )
    return rows


def _transactions(
    rng: np.random.Generator, n_txn: int, account_ids: list[int], vip_account_ids: list[int]
) -> list[tuple]:
    """Sinh giao dịch CÓ SKEW: ~70% giao dịch dồn vào vài tài khoản VIP."""
    rows = []
    base_day = 0  # ngày 0..120 (tương đối)
    for tid in range(1, n_txn + 1):
        if rng.random() < 0.70 and vip_account_ids:
            acc = vip_account_ids[int(rng.integers(0, len(vip_account_ids)))]
        else:
            acc = account_ids[int(rng.integers(0, len(account_ids)))]
        ttype = TXN_TYPES[int(rng.integers(0, len(TXN_TYPES)))]
        amount = int(np.clip(rng.lognormal(14.0, 1.0), 10_000, 2_000_000_000))
        day = int(rng.integers(base_day, base_day + 120))
        rows.append((tid, acc, ttype, amount, day))
    return rows


def _loans(rng: np.random.Generator, n_customers: int) -> list[tuple]:
    rows = []
    lid = 0
    for cid in range(1, n_customers + 1):
        if rng.random() < 0.4:  # ~40% khách có khoản vay
            lid += 1
            principal = int(np.clip(rng.lognormal(18.0, 0.6), 10_000_000, 5_000_000_000))
            term = int(rng.choice([6, 12, 24, 36, 48, 60]))
            paid = int(principal * float(np.clip(rng.beta(2, 2), 0, 1)))
            status = LOAN_STATUS[int(rng.integers(0, len(LOAN_STATUS)))]
            dpd = 0 if status in ("current", "closed") else int(rng.integers(1, 180))
            rows.append((lid, cid, principal, term, paid, status, dpd))
    return rows


def _bureau(rng: np.random.Generator, n_customers: int) -> list[tuple]:
    rows = []
    for cid in range(1, n_customers + 1):
        # điểm CIC kiểu 300..850
        score = int(np.clip(rng.normal(650, 90), 300, 850))
        n_inquiries = int(rng.integers(0, 8))
        rows.append((cid, score, n_inquiries))
    return rows


def generate(spark: SparkSession, cfg: Config) -> None:
    rng = np.random.default_rng(cfg.random_seed)
    logger.info(
        "Sinh dữ liệu: {} khách, {} giao dịch, {} VIP",
        cfg.num_customers,
        cfg.num_transactions,
        cfg.num_vip_customers,
    )

    cust = _customers(rng, cfg.num_customers)
    acc = _accounts(rng, cfg.num_customers)
    account_ids = [a[0] for a in acc]
    # tài khoản của các khách VIP đầu tiên = hot key
    vip_account_ids = [a[0] for a in acc if a[1] <= cfg.num_vip_customers]
    txn = _transactions(rng, cfg.num_transactions, account_ids, vip_account_ids)
    loans = _loans(rng, cfg.num_customers)
    bureau = _bureau(rng, cfg.num_customers)

    cust_schema = T.StructType(
        [
            T.StructField("customer_id", T.IntegerType()),
            T.StructField("customer_code", T.StringType()),
            T.StructField("cccd", T.StringType()),
            T.StructField("province", T.StringType()),
            T.StructField("occupation", T.StringType()),
            T.StructField("age", T.IntegerType()),
            T.StructField("monthly_income", T.LongType()),
        ]
    )
    acc_schema = T.StructType(
        [
            T.StructField("account_id", T.IntegerType()),
            T.StructField("customer_id", T.IntegerType()),
            T.StructField("account_type", T.StringType()),
            T.StructField("opening_balance", T.LongType()),
        ]
    )
    txn_schema = T.StructType(
        [
            T.StructField("txn_id", T.IntegerType()),
            T.StructField("account_id", T.IntegerType()),
            T.StructField("txn_type", T.StringType()),
            T.StructField("amount", T.LongType()),
            T.StructField("txn_day", T.IntegerType()),
        ]
    )
    loan_schema = T.StructType(
        [
            T.StructField("loan_id", T.IntegerType()),
            T.StructField("customer_id", T.IntegerType()),
            T.StructField("principal", T.LongType()),
            T.StructField("term_months", T.IntegerType()),
            T.StructField("amount_paid", T.LongType()),
            T.StructField("status", T.StringType()),
            T.StructField("days_past_due", T.IntegerType()),
        ]
    )
    bureau_schema = T.StructType(
        [
            T.StructField("customer_id", T.IntegerType()),
            T.StructField("bureau_score", T.IntegerType()),
            T.StructField("num_inquiries", T.IntegerType()),
        ]
    )

    spark.createDataFrame(cust, cust_schema).write.mode("overwrite").parquet(cfg.customers_path)
    spark.createDataFrame(acc, acc_schema).write.mode("overwrite").parquet(cfg.accounts_path)
    spark.createDataFrame(txn, txn_schema).write.mode("overwrite").parquet(cfg.transactions_path)
    spark.createDataFrame(loans, loan_schema).write.mode("overwrite").parquet(cfg.loans_path)
    spark.createDataFrame(bureau, bureau_schema).write.mode("overwrite").parquet(cfg.bureau_path)
    logger.info("Đã ghi 5 bảng parquet vào {}", cfg.data_dir)
