# GiaoNhanh — Pipeline xử lý log giao nhận bằng Bash (Buổi 1: Linux/Shell)

Demo **end-to-end thuần Bash + coreutils** (KHÔNG Python/Spark) cho khoá
*Data Engineer: Zero to Hero*. Pipeline đọc **log scan bưu kiện** từ nhiều hub
giao hàng, làm sạch & kiểm định dữ liệu, tính **KPI**, rồi xuất **báo cáo
`.txt` + `.csv`**.

Công ty giả định: **GiaoNhanh** — chuyển phát nhanh tại Việt Nam (TP.HCM,
Hà Nội, Đà Nẵng, Cần Thơ).

Kỹ năng Buổi 1 được minh hoạ: `grep` `awk` `sed` `sort` `uniq` `cut`, pipes,
`getopts`, `set -euo pipefail`, `Makefile`, `cron`, `tmux`.

---

## Kiến trúc

```
                        +------------------------+
                        |  bin/generate_logs.sh  |  (sinh log giả lập N ngày)
                        +-----------+------------+
                                    | raw pipe-delimited
                                    v
        data/raw/scan_YYYYMMDD.psv  (timestamp|parcel_id|hub|status|
                                     driver|weight_g|cod_vnd|province)
                                    |
            +-----------------------+------------------------+
            |                pipeline.sh (orchestrator)       |
            |   logs/ <- tee   |  exit codes: 2/3/4 theo bước |
            +----+--------------+-------------------+---------+
                 |                                  |
                 v                                  |
        +----------------+                          |
        |  bin/ingest.sh |  validate + chuẩn hoá    |
        +----+------+----+                          |
             |      |                               |
   data/staging/   data/rejects/  (dòng hỏng + lý do)
   scans.psv (sạch)                                 |
             |                                       |
             v                                       |
        +-------------------+                        |
        | bin/transform.sh  |  awk group-by / ratio  |
        +---------+---------+  / field-math (SLA)    |
                  | data/processed/*.psv             |
                  |  parcel_final, kpi_success,      |
                  |  kpi_sla_by_hub, kpi_cod_by_     |
                  |  province, kpi_top_drivers,      |
                  |  kpi_stuck_in_transit            |
                  v                                  |
        +-----------------+                          |
        |  bin/report.sh  | <------------------------+
        +--------+--------+
                 | data/reports/
                 |   report_YYYY-MM-DD.txt
                 |   kpi_*_YYYY-MM-DD.csv
                 v
             stdout (bảng tóm tắt đẹp)
```

Toàn bộ logic chung (log màu, `die`, `require_cmd`, đường dẫn chuẩn, schema)
nằm trong `bin/lib/common.sh` và được `source` vào mọi script.

---

## Yêu cầu môi trường

- `bash` >= 4 (macOS có thể là bash 3.2 — vẫn chạy được vì dùng cú pháp tương thích).
- coreutils chuẩn: `awk` (BSD/GNU đều ổn), `sed`, `sort`, `uniq`, `cut`, `wc`, `date`, `find`.
- `make`, `tmux` (tuỳ chọn), `cron`/`crontab` (cho lịch chạy).

Không cần cài thêm gì. Mọi dữ liệu tự sinh trong thư mục `data/`.

---

## Chạy thử trong 60 giây

```bash
cd buoi-01-linux/demo
chmod +x bin/*.sh bin/lib/common.sh pipeline.sh tests/test_pipeline.sh

make all     # clean -> sinh log 3 ngày -> ingest -> transform -> report
make test    # self-test trên sample/ cố định, assert KPI số học (PASS/FAIL)
```

Xem báo cáo:

```bash
ls data/reports/
cat data/reports/report_*.txt
```

Chỉ chạy pipeline trên một file cố định (vd dữ liệu mẫu):

```bash
./pipeline.sh -f sample/orders_sample.psv
```

---

## Các target Makefile

| Target             | Tác dụng                                                      |
|--------------------|--------------------------------------------------------------|
| `make gen-data`    | Sinh log raw giả llập (`DAYS=3 SEED=42`, có thể override)     |
| `make run`         | Chạy full pipeline trên `data/raw`                           |
| `make report`      | Chạy lại bước báo cáo từ `data/processed`                    |
| `make test`        | Self-test trên `sample/` (assert KPI cụ thể, exit 1 nếu fail) |
| `make clean`       | Xoá toàn bộ dữ liệu sinh ra + log                            |
| `make all`         | `clean` → `gen-data` → `run` (kết thúc xanh)                 |
| `make install-cron`| In hướng dẫn cài crontab                                    |
| `make help`        | Liệt kê target                                              |

Ví dụ override tham số: `make gen-data DAYS=7 SEED=99`.

---

## Luồng dữ liệu & schema

Mỗi dòng log raw (phân tách bằng `|`):

```
timestamp | parcel_id | hub | status | driver | weight_g | cod_vnd | province
```

- `status` hợp lệ: `PICKED_UP, IN_TRANSIT, OUT_FOR_DELIVERY, DELIVERED, FAILED, RETURNED`.
- `cod_vnd`: tiền VND, không thập phân (vd `45000`); chỉ ghi nhận tại bước `DELIVERED`.
- Một bưu kiện có nhiều dòng scan; **trạng thái cuối** = dòng mới nhất theo timestamp.

### Bước ingest — kiểm định & cách ly dòng hỏng

`ingest.sh` dùng `sed` làm sạch khoảng trắng quanh `|`, rồi `awk` kiểm:

1. đúng 8 cột;
2. timestamp đúng `YYYY-MM-DD HH:MM:SS` (giờ < 24, phút/giây < 60);
3. `status` thuộc tập hợp lệ;
4. `weight_g` là số nguyên > 0;
5. `cod_vnd` là số nguyên ≥ 0.

Dòng vi phạm bị đẩy sang `data/rejects/rejects_<ts>.psv` kèm **lý do** (vd
`#BAD_TIMESTAMP_RANGE|...`). Dòng sạch ghi vào `data/staging/scans.psv`,
sort theo `parcel_id` rồi `timestamp`.

### Bước transform — KPI bằng awk

- **parcel_final**: rút gọn N dòng scan → 1 dòng/bưu kiện (trạng thái mới nhất),
  dùng *associative array*.
- **kpi_success**: tỉ lệ giao thành công `DELIVERED / tổng` (ratio).
- **kpi_sla_by_hub**: group-by hub → tổng, đã giao, % thành công, **lead time
  trung bình (phút)** = `(epoch_cuối − epoch_đầu)/60` (field math trên timestamp).
- **kpi_cod_by_province**: tổng COD thu hộ theo tỉnh (chỉ đơn DELIVERED).
- **kpi_top_drivers**: `awk | sort | uniq -c | sort -nr | sed` → xếp hạng tài xế.
- **kpi_stuck_in_transit**: bưu kiện trạng thái cuối còn `IN_TRANSIT`.

### Bước report

`report.sh` tự vẽ **bảng có khung** bằng awk, định dạng tiền VND có dấu chấm
ngăn cách (`sed`), xuất `.txt` + nhiều `.csv` (đổi `|`→`,`) và in tóm tắt ra stdout.

---

## Output mong đợi (trên `sample/orders_sample.psv`)

Dataset mẫu cố định: 10 bưu kiện + 4 dòng hỏng. KPI tính tay (cũng là các
assert trong test):

- Tổng = 10, DELIVERED = 6, FAILED = 1, RETURNED = 1 → **tỉ lệ giao = 60.0%**.
- Kẹt `IN_TRANSIT` = 2 (GN0004, GN0009).
- COD: TP.HCM = 455.000, Hà Nội = 320.000, Đà Nẵng = 130.000 → tổng **905.000 VND**.
- SLA: `HUB_HCM_Q1` 4/3, `HUB_HN_CG` 3/1, `HUB_DN_HC` 3/2.
- Rejects = 4 dòng.

---

## Cron — chạy hằng ngày

File mẫu: `cron/giaonhanh.cron` (đã có log rotation).

```bash
# Sửa DEMO_ROOT trong file cho khớp máy bạn, rồi nạp:
crontab cron/giaonhanh.cron
crontab -l          # kiểm tra
```

Mặc định:

- `01:00` mỗi ngày: chạy `./pipeline.sh` (log ghi vào `logs/`).
- `01:30`: gzip log cũ hơn 7 ngày; xoá `.gz` cũ hơn 30 ngày (`find -mtime`).
- Thứ Hai `06:00`: dọn rejects cũ hơn 14 ngày.

Hoặc xem hướng dẫn nhanh: `make install-cron`.

---

## tmux — chạy nền & theo dõi

Pipeline có thể chạy lâu (nhiều ngày log). Dùng `tmux` để chạy nền, ngắt SSH
vẫn không mất tiến trình:

```bash
tmux new -s giaonhanh          # tạo session
make all                       # chạy trong session
#  Ctrl-b  d                   # detach (pipeline vẫn chạy)
tmux attach -t giaonhanh       # quay lại xem tiến độ
tmux ls                        # liệt kê session

# Theo dõi log trực tiếp ở một pane khác:
#  Ctrl-b  "   (chia ngang)
tail -f logs/pipeline_*.log
```

---

## Troubleshooting

| Triệu chứng | Nguyên nhân & cách xử lý |
|-------------|--------------------------|
| `Permission denied` khi chạy script | Chưa `chmod +x`. Chạy: `chmod +x bin/*.sh bin/lib/common.sh pipeline.sh tests/test_pipeline.sh` |
| `Thiếu lệnh bắt buộc: 'awk'` | Cài coreutils/gawk (`brew install gawk` hoặc `apt install gawk`). |
| `Không có file raw nào trong data/raw` | Chạy `make gen-data` (hoặc `make all`) trước khi `make run`. |
| `Không có dữ liệu staging` ở transform | Bước ingest chưa chạy/không có dòng sạch. Kiểm tra `data/rejects/`. |
| `make test` FAIL | Xem dòng `[FAIL]` để biết KPI nào lệch; so với "Output mong đợi". |
| Exit code 2/3/4 từ `pipeline.sh` | Lỗi tương ứng ingest/transform/report. Đọc `logs/pipeline_<ts>.log`. |
| Cron không chạy | Kiểm tra `DEMO_ROOT` trong `cron/giaonhanh.cron` đúng đường dẫn tuyệt đối; xem `logs/cron.out`. |

---

## Cây thư mục

```
demo/
├── README.md
├── Makefile
├── .gitignore
├── pipeline.sh
├── bin/
│   ├── generate_logs.sh
│   ├── ingest.sh
│   ├── transform.sh
│   ├── report.sh
│   └── lib/common.sh
├── cron/giaonhanh.cron
├── tests/test_pipeline.sh
├── sample/orders_sample.psv
└── data/.gitkeep        (các thư mục con sinh khi chạy)
```
