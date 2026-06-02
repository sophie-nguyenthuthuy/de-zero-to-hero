# Kết nối Metabase với ClickHouse + 4 dashboard mẫu

> Phần này dùng cho **stack đầy đủ** (`make up`). Nếu chỉ muốn xem nhanh KPI
> mà không cần BI tool, dùng DuckDB + query API (`make local`, `make api`).

## 1. Khởi động stack

```bash
cp .env.example .env
make up            # clickhouse + metabase
make load-ch       # tạo dim_*, fact_sales
make marts-ch      # tạo materialized views + marts
```

- ClickHouse HTTP: http://localhost:8123
- Metabase: http://localhost:3000

## 2. Cài driver ClickHouse cho Metabase

Metabase bản gốc chưa có sẵn driver ClickHouse. Tải plugin cộng đồng
`clickhouse.metabase-driver.jar` (repo `ClickHouse/metabase-clickhouse-driver`)
và đặt vào volume `metabase_data` (thư mục `/plugins`), rồi `make down && make up`.

## 3. Tạo kết nối (Admin → Databases → Add database)

| Trường | Giá trị |
|--------|---------|
| Database type | ClickHouse |
| Host | `clickhouse` (trong Docker network) |
| Port | `8123` |
| Database name | `sieuthimini` |
| Username | giá trị `CLICKHOUSE_USER` (mặc định `stm`) |
| Password | giá trị `CLICKHOUSE_PASSWORD` |

Metabase sẽ tự "sync" và nhận diện `dim_*`, `fact_sales`, `mart_*`.

## 4. Bốn câu hỏi / card cho Dashboard "SiêuThịMini – Tổng quan kinh doanh"

### Card 1 — Doanh thu theo ngày (Line chart)
Nguồn: `mart_daily_sales`. SQL:
```sql
SELECT order_date,
       sumMerge(revenue_state) AS revenue
FROM sieuthimini.mart_daily_sales
GROUP BY order_date
ORDER BY order_date;
```
Hiển thị: trục X = `order_date`, trục Y = `revenue` (định dạng VND). Cho thấy
xu hướng doanh thu toàn chuỗi theo thời gian.

### Card 2 — Top 10 sản phẩm theo doanh thu (Bar chart ngang)
Nguồn: `mart_top_products`.
```sql
SELECT product_name,
       sumMerge(revenue_state) AS revenue
FROM sieuthimini.mart_top_products
GROUP BY product_key, product_name
ORDER BY revenue DESC
LIMIT 10;
```
Hiển thị: bar ngang, sắp xếp giảm dần. Phục vụ quyết định trưng bày/nhập hàng.

### Card 3 — Cơ cấu doanh thu theo ngành hàng (Pie / Donut)
Nguồn: `mart_daily_sales`.
```sql
SELECT category,
       sumMerge(revenue_state) AS revenue
FROM sieuthimini.mart_daily_sales
GROUP BY category
ORDER BY revenue DESC;
```
Hiển thị: pie theo `category` (Thực phẩm, Đồ uống, Hoá mỹ phẩm…). Cho thấy
ngành hàng nào đóng góp doanh thu lớn nhất.

### Card 4 — Phân khúc khách hàng RFM (Table + filter)
Nguồn: `mart_customer_rfm`.
```sql
SELECT customer_name, loyalty_tier,
       recency_days, frequency, monetary,
       rfm_score, segment
FROM sieuthimini.mart_customer_rfm
ORDER BY monetary DESC;
```
Hiển thị: bảng, thêm filter theo `segment` (VIP / Trung thành / Nguy cơ rời bỏ /
Thông thường). Phục vụ marketing chăm sóc khách trung thành & "win-back" KH
nguy cơ rời bỏ.

## 5. Lắp 4 card vào 1 dashboard
New → Dashboard → "SiêuThịMini – Tổng quan kinh doanh" → thêm 4 card trên,
thêm **filter cấp dashboard** theo `store` và `order_date` để lọc liên thông.

> Ghi chú: các metric (revenue, aov, basket_size) trùng định nghĩa với
> `src/serving/semantic.py` — một nguồn sự thật duy nhất giữa API và BI.
