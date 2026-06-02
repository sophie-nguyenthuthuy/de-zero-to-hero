# PhởViệt ETL — Demo Buổi 2 (Python for Data Engineering)

Pipeline ETL **thuần Python** (không DB, không Spark, không API) nạp dữ liệu
bán hàng POS hằng ngày của chuỗi nhà hàng **PhởViệt** từ nhiều định dạng
(**CSV + JSONL**), **validate → làm sạch → làm giàu**, rồi ghi ra **Parquet
phân vùng** kèm **báo cáo tổng hợp ngày** (JSON + bảng `rich`).

Demo minh hoạ trọn bộ kỹ năng Buổi 2: `uv` project, `pandas`/`pyarrow`,
`pydantic v2`, `loguru`, `rich`, `tqdm`, `typer`, kiến trúc **phân lớp**
(extractors / transformers / loaders), **custom exceptions**, **Result[T]**,
`pytest`/`ruff`/`black`/`mypy`.

---

## Kiến trúc (layered ETL)

```
                 ┌──────────────────────────────────────────────┐
   data/*.csv    │                  PIPELINE                     │
   data/*.jsonl  │   (orchestration + loguru + metrics + tqdm)   │
        │        └──────────────────────────────────────────────┘
        ▼                 │                │                │
 ┌─────────────┐   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
 │  EXTRACT    │──▶│  TRANSFORM  │─▶│   LOAD      │  │   REPORT    │
 │ csv/jsonl   │   │ 8 bước:     │  │ Parquet     │  │ JSON +      │
 │ (chunked)   │   │ dedupe→     │  │ phân vùng   │  │ rich table  │
 │             │   │ validate→   │  │ branch/date │  │             │
 │             │   │ parse dt→   │  └─────────────┘  └─────────────┘
 │             │   │ derive→     │         ▲                ▲
 │             │   │ compute→    │         │                │
 │             │   │ branch norm→│   out/sales/        out/summary.json
 │             │   │ cast→enrich │   branch_code=Q1/
 └─────────────┘   └─────────────┘   sale_date=.../part.parquet
                          │
                          ▼
                   ┌─────────────┐
                   │ QUARANTINE  │  bản ghi lỗi + lý do (rejected)
                   └─────────────┘
```

Mỗi bản ghi lỗi (món lạ, VAT sai, thời gian hỏng, chi nhánh/payment không hợp
lệ, trùng `txn_id`…) bị **cách ly** kèm lý do thay vì làm sập pipeline; số
lượng được tổng hợp trong báo cáo.

### Cấu trúc thư mục

```
demo/
├── src/phoviet_etl/
│   ├── config.py            # pydantic-settings + danh mục chi nhánh/món/payment
│   ├── models.py            # PosTransaction (raw) + CleanSale (validated)
│   ├── result.py            # Result[T] + cây ETLError
│   ├── extractors/          # base + csv + jsonl (đọc chunked)
│   ├── transformers/        # sale_transformer: pipeline 8 bước
│   ├── loaders/             # parquet_loader + report_loader
│   ├── pipeline.py          # orchestration + metrics
│   └── cli.py               # typer CLI
├── scripts/generate_sample.py
├── tests/                   # pytest: models, transformer, extractors, pipeline
└── sample/                  # dữ liệu cố định cho test/demo
```

---

## Cài đặt (đường chính: `uv`)

```bash
# Cài uv nếu chưa có: https://docs.astral.sh/uv/
uv sync --extra dev      # tạo .venv + cài deps (gồm dev)
```

> Không có `uv`? Fallback: `python3 -m venv .venv && source .venv/bin/activate
> && pip install -e ".[dev]"` rồi thay `uv run` bằng chạy trực tiếp.

---

## Chạy thử 60 giây

```bash
make setup        # 1) tạo venv + deps
make run-sample   # 2) ETL trên sample/ cố định, in bảng rich + ghi out/
# hoặc trực tiếp:
uv run python -m phoviet_etl.cli --input sample --out out --report
```

Sinh dữ liệu lớn hơn rồi chạy:

```bash
make gen-data     # sinh data/*.csv + data/*.jsonl (nhiều ngày, có bản ghi lỗi)
make run          # ETL trên data/
```

Hoặc một phát ăn ngay (setup + gen + run + test + lint):

```bash
make all
```

---

## Các flag CLI

| Flag | Viết tắt | Mặc định | Ý nghĩa |
|------|----------|----------|---------|
| `--input` | `-i` | `sample` | Thư mục chứa file POS (CSV/JSONL) |
| `--out` | `-o` | `out` | Thư mục ghi Parquet + report |
| `--branch` | `-b` | _none_ | Lọc theo mã chi nhánh (Q1, CG, TB, HK) |
| `--date` | `-d` | _none_ | Lọc theo ngày `YYYY-MM-DD` |
| `--report` | `-r` | tắt | Sinh `summary.json` + in bảng `rich` |
| `--dry-run` | | tắt | Chạy thử, không ghi ra đĩa |
| `--verbose` | `-v` | tắt | Bật log DEBUG |

Mã thoát: `0` thành công · `1` lỗi ETL · `2` không có bản ghi sạch sau khi lọc.

---

## Output

```
out/
├── sales/
│   ├── branch_code=Q1/sale_date=2026-05-30/<...>.parquet
│   ├── branch_code=CG/sale_date=2026-05-30/<...>.parquet
│   └── ...
└── summary.json          # rows_in/out/rejected, doanh thu/VAT theo chi nhánh & payment
```

---

## Test / Lint / Typecheck

```bash
make test        # pytest + coverage (mục tiêu > 85% trên src)
make lint        # ruff check
make fmt         # black + ruff --fix
make typecheck   # mypy
```

---

## Docker

```bash
docker build -t phoviet-etl .
docker run --rm -v "$PWD/out:/data/out" phoviet-etl   # chạy ETL trên sample/
```
