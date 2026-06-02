# Buổi 10 — Apache Flink: Stream Processing cho "NôngTrạiThôngMinh"

Demo xử lý **luồng (stream)** dữ liệu IoT nông trại thông minh bằng **Apache
Flink (PyFlink)**: cảm biến phát sự kiện liên tục → Kafka → Flink tính trung
bình theo cửa sổ thời gian, phát **cảnh báo** (tưới khi đất khô, sốc nhiệt khi
nóng kéo dài) → ghi ra Kafka.

Bài học minh hoạ trọn bộ ngữ nghĩa streaming **thật**: *event time*, *watermark*,
*tumbling / sliding / session window*, *keyed state* và *CEP-style alert*.

> Điểm mấu chốt: toàn bộ **logic window + alert** được viết lại bằng **Python
> thuần** (`windowing.py`) và **unit-test chính xác** + chạy qua **simulator**
> KHÔNG cần Flink/Kafka. Nhờ vậy demo luôn reproducible kể cả khi không dựng
> được cluster.

---

## 1. Kiến trúc streaming

```
                          NôngTrạiTHÔNG MINH (Đà Lạt / Lâm Đồng / Đơn Dương)

  ┌────────────┐   sự kiện (event-time)    ┌──────────────────────────────────┐
  │  Cảm biến  │  device_id, farm, metric, │             Apache Flink          │
  │ nhiệt độ,  │──value, event_time_ms────▶│                                   │
  │ độ ẩm đất, │       (JSON)              │  Kafka source ──▶ WATERMARK        │
  │ ánh sáng…  │                          │      │  (event - allowed_lateness) │
  └────────────┘                          │      ▼                             │
        │                                 │  ┌──────────────┐  ┌─────────────┐ │
        ▼                                 │  │ TUMBLING win │  │ KEYED STATE │ │
  ┌────────────┐    topic                 │  │ AVG(farm,    │  │ sustained   │ │
  │   Kafka     │  sensor-readings ───────▶│  │  metric)     │  │ breach(CEP) │ │
  │  (KRaft)    │                          │  └──────┬───────┘  └──────┬──────┘ │
  └────────────┘                          │         │  threshold rule │        │
                                          │         └────────┬────────┘        │
                                          └──────────────────┼─────────────────┘
                                                             ▼
                                             topic sensor-alerts ──▶ ⚠ cảnh báo
                                             (low / high / sustained_high)
```

Kênh dữ liệu: **sensors → Kafka → Flink → alerts/sink**.

---

## 2. Khái niệm cốt lõi

### Event time vs Processing time
- **Event time** = thời điểm cảm biến *đo* (`event_time_ms`). Đây là trục thời
  gian dùng cho window — kết quả **tất định**, không phụ thuộc lúc Flink xử lý.
- **Processing time** = thời điểm Flink *nhận/xử lý*. Nhanh nhưng không
  reproducible (phụ thuộc độ trễ mạng, tải máy).
- Demo dùng **event time** xuyên suốt.

### Watermark
Sự kiện có thể **đến trễ / sai thứ tự**. Watermark là "đồng hồ logic":
```
watermark = max(event_time đã thấy) − allowed_lateness   (mặc định 10s)
```
Sự kiện có `event_time < watermark` bị coi là **muộn (late)** và **bị DROP**
(đúng ngữ nghĩa Flink khi không cấu hình side-output). Xem
`StreamProcessor._is_late` và test `test_late_event_dropped`.

### Các loại window
| Loại | Mô tả | Trong demo |
|------|-------|------------|
| **Tumbling** | cửa sổ rời nhau, cùng độ rộng (vd 60s) | AVG(farm, metric) mỗi phút |
| **Sliding** | cửa sổ **chồng lấn** (size 60s, slide 30s) | trung bình trượt mượt hơn |
| **Session** | gom theo khoảng nghỉ (gap) giữa các sự kiện | nêu khái niệm (mở rộng) |

### Keyed state (CEP-style)
Cảnh báo **"nhiệt độ vượt ngưỡng KÉO DÀI"** cần *nhớ* mốc bắt đầu vi phạm theo
từng khoá `(farm, metric)` — đó là **keyed state**. Khi vi phạm liên tục
≥ `sustained_breach_ms` (mặc định 120s theo event-time) → phát `SUSTAINED_HIGH`,
và chỉ **fire một lần** cho mỗi đợt. Hạ nhiệt → state **reset**. Xem
`StreamProcessor._sustained_alerts` và test `test_sustained_breach_fires_once`,
`test_breach_reset_prevents_sustained`.

---

## 3. Chạy thử KHÔNG cần cluster (simulator)

Không cần Docker, không cần Flink, không cần Kafka:

```bash
pip install -e ".[dev]"     # pydantic + loguru + pytest + ruff
make test                   # unit test lõi windowing/alert (chính xác)
make lint                   # ruff
make simulate               # replay sự kiện qua ĐÚNG logic của Flink job
```

`make simulate` phát các sự kiện kịch bản qua `windowing.StreamProcessor` rồi in:
trung bình tumbling window, các **Alert** (low/high/sustained) và số sự kiện
**đến muộn bị drop**. Đây chính là logic mà `flink_job.py` chạy phân tán.

---

## 4. Chạy trên Flink (compose + submit)

Cần Docker. Dựng cluster Flink (JobManager+TaskManager) + Kafka (KRaft) + kafka-ui:

```bash
cp .env.example .env
make up            # Flink UI: http://localhost:8081 | Kafka UI: http://localhost:8080
make produce       # đẩy sự kiện cảm biến vào topic sensor-readings
make submit        # submit PyFlink Table API job (flink_job.py) lên JobManager
make down          # tắt + xoá volume
```

- `flink_job.py` có **2 pipeline**:
  - **Table API / SQL** (`build_table_pipeline`): Kafka source + `WATERMARK` +
    `TUMBLE(...)` AVG → alert ngưỡng → Kafka sink.
  - **DataStream API** (`build_datastream_pipeline`): `key_by(farm,metric)` +
    `KeyedProcessFunction` giữ `ValueState` cho **sustained breach**.

> File `flink_job.py` có thể **không chạy** ở máy thiếu cluster — đó là lý do
> ngữ nghĩa được phản chiếu & kiểm thử trong `windowing.py`/simulator.

---

## 5. Cấu trúc thư mục

```
demo/
├── README.md
├── docker-compose.yml         # Flink JM/TM + Kafka(KRaft) + kafka-ui
├── conf/flink-conf.yaml
├── .env.example  .gitignore
├── pyproject.toml             # pydantic, loguru, kafka-python; dev: pytest, ruff
├── Makefile                   # up/down/submit/produce/simulate/test/lint/clean/all
├── src/streaming/
│   ├── config.py              # ngưỡng + window/watermark + Kafka (env)
│   ├── models.py              # SensorReading, Alert (pydantic)
│   ├── windowing.py           # ★ LÕI THUẦN PYTHON: window + alert (testable)
│   ├── generate_sensors.py    # producer: stdout (simulator) hoặc Kafka
│   ├── simulator.py           # replay qua windowing.py — KHÔNG cần infra
│   └── flink_job.py           # PyFlink Table API + DataStream (keyed state)
└── tests/
    ├── test_windowing.py      # avg window, sustained, reset, late-drop, watermark
    ├── test_models.py
    └── fixtures/sequences.py  # chuỗi sự kiện tất định
```

---

## 6. Ngưỡng & cấu hình (mặc định)

| Tham số | Giá trị | Ý nghĩa |
|---------|---------|---------|
| `THR_DO_AM_DAT_LOW` | 30% | độ ẩm đất dưới mức → cảnh báo **tưới** |
| `THR_NHIET_DO_HIGH` | 35°C | nhiệt độ vượt → cảnh báo nóng |
| `ALERT_SUSTAINED_MS` | 120000 | nóng **kéo dài** ≥ 2 phút → `SUSTAINED_HIGH` |
| `WIN_TUMBLING_MS` | 60000 | tumbling 60s |
| `WIN_SLIDING_SIZE/SLIDE_MS` | 60000 / 30000 | sliding 60s, trượt 30s |
| `WIN_ALLOWED_LATENESS_MS` | 10000 | độ trễ watermark cho phép |

Đổi bằng biến môi trường (xem `.env.example`) — cả test, simulator và Flink job
đều đọc chung `config.py`.
