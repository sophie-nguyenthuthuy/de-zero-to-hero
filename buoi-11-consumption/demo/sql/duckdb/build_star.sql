-- =====================================================================
-- SiêuThịMini - Serving layer: STAR SCHEMA + MARTS trên DuckDB
-- =====================================================================
-- Tiền đề: build_duckdb.py đã register 5 view raw:
--   raw_sales, raw_store, raw_product, raw_customer, raw_employee
-- File này dựng:
--   - dim_* (conformed dimensions, surrogate key)
--   - fact_sales (grain = 1 line item)
--   - các mart pre-aggregate (doanh thu ngày/cửa hàng/ngành, top SP, RFM, basket)
-- DuckDB chạy tuần tự từng câu lệnh.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1) DIMENSIONS (conformed dims, surrogate key = *_key)
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_store AS
SELECT
    ROW_NUMBER() OVER (ORDER BY store_id) AS store_key,  -- surrogate key
    store_id      AS store_nk,                            -- natural key
    store_name,
    city,
    region
FROM raw_store;

CREATE OR REPLACE TABLE dim_product AS
SELECT
    ROW_NUMBER() OVER (ORDER BY product_id) AS product_key,
    product_id    AS product_nk,
    product_name,
    category,
    unit_price    AS list_price
FROM raw_product;

CREATE OR REPLACE TABLE dim_employee AS
SELECT
    ROW_NUMBER() OVER (ORDER BY employee_id) AS employee_key,
    employee_id   AS employee_nk,
    employee_name,
    role,
    store_id      AS store_nk
FROM raw_employee;

-- dim_customer: thêm member "Khách vãng lai" (customer_id = 0) để fact luôn join được
CREATE OR REPLACE TABLE dim_customer AS
SELECT
    ROW_NUMBER() OVER (ORDER BY customer_id) AS customer_key,
    customer_id   AS customer_nk,
    customer_name,
    loyalty_tier
FROM (
    SELECT 0 AS customer_id, 'Khách vãng lai' AS customer_name, 'Vãng lai' AS loyalty_tier
    UNION ALL
    SELECT customer_id, customer_name, loyalty_tier FROM raw_customer
) c;

-- dim_date: dim thời gian sinh từ dải ngày trong sales
CREATE OR REPLACE TABLE dim_date AS
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,  -- surrogate dạng YYYYMMDD
    d                          AS full_date,
    EXTRACT(year  FROM d)      AS year,
    EXTRACT(month FROM d)      AS month,
    EXTRACT(day   FROM d)      AS day,
    EXTRACT(dow   FROM d)      AS day_of_week,
    CASE WHEN EXTRACT(dow FROM d) IN (0, 6) THEN TRUE ELSE FALSE END AS is_weekend
FROM (
    SELECT DISTINCT CAST(order_date AS DATE) AS d FROM raw_sales
) s;

-- ---------------------------------------------------------------------
-- 2) FACT_SALES (grain = 1 line item). Chỉ chứa surrogate key + measure.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_sales AS
SELECT
    s.order_id,
    dd.date_key,
    ds.store_key,
    dp.product_key,
    dc.customer_key,
    de.employee_key,
    s.quantity,
    s.unit_price,
    s.line_amount
FROM raw_sales s
JOIN dim_date     dd ON dd.full_date    = CAST(s.order_date AS DATE)
JOIN dim_store    ds ON ds.store_nk     = s.store_id
JOIN dim_product  dp ON dp.product_nk   = s.product_id
JOIN dim_customer dc ON dc.customer_nk  = s.customer_id
JOIN dim_employee de ON de.employee_nk  = s.employee_id;

-- View tiện dụng: fact đã "làm phẳng" với các cột dimension hay dùng.
-- Semantic layer build_query() chạy trên view này (alias f).
CREATE OR REPLACE VIEW fact_sales_enriched AS
SELECT
    f.order_id,
    f.quantity,
    f.unit_price,
    f.line_amount,
    dd.full_date     AS order_date,
    dd.year, dd.month, dd.is_weekend,
    ds.store_key, ds.store_name, ds.city, ds.region,
    dp.product_key, dp.product_name, dp.category,
    dc.customer_key, dc.customer_name, dc.loyalty_tier
FROM fact_sales f
JOIN dim_date     dd ON dd.date_key     = f.date_key
JOIN dim_store    ds ON ds.store_key    = f.store_key
JOIN dim_product  dp ON dp.product_key  = f.product_key
JOIN dim_customer dc ON dc.customer_key = f.customer_key;

-- ---------------------------------------------------------------------
-- 3) MARTS (pre-aggregation: tính sẵn để dashboard/API đọc cực nhanh)
-- ---------------------------------------------------------------------

-- 3.1 Doanh thu theo NGÀY x CỬA HÀNG x NGÀNH HÀNG
CREATE OR REPLACE TABLE mart_daily_sales AS
SELECT
    dd.full_date                         AS order_date,
    ds.store_key,
    ds.store_name,
    ds.region,
    dp.category,
    COUNT(DISTINCT f.order_id)           AS orders,
    SUM(f.quantity)                      AS units,
    SUM(f.line_amount)                   AS revenue,
    SUM(f.line_amount) * 1.0
        / COUNT(DISTINCT f.order_id)     AS aov
FROM fact_sales f
JOIN dim_date    dd ON dd.date_key  = f.date_key
JOIN dim_store   ds ON ds.store_key = f.store_key
JOIN dim_product dp ON dp.product_key = f.product_key
GROUP BY 1, 2, 3, 4, 5;

-- 3.2 Top sản phẩm theo doanh thu (toàn chuỗi)
CREATE OR REPLACE TABLE mart_top_products AS
SELECT
    dp.product_key,
    dp.product_name,
    dp.category,
    SUM(f.quantity)        AS units,
    SUM(f.line_amount)     AS revenue,
    RANK() OVER (ORDER BY SUM(f.line_amount) DESC) AS revenue_rank
FROM fact_sales f
JOIN dim_product dp ON dp.product_key = f.product_key
GROUP BY 1, 2, 3;

-- 3.3 RFM khách hàng loyalty (bỏ Khách vãng lai customer_nk = 0)
--   Recency  = số ngày từ lần mua gần nhất tới ngày chốt (max ngày trong data)
--   Frequency= số đơn
--   Monetary = tổng chi tiêu
--   Chia band 1..4 theo NTILE; rfm_score nối chuỗi; segment phân khúc.
CREATE OR REPLACE TABLE mart_customer_rfm AS
WITH bounds AS (
    SELECT MAX(full_date) AS as_of_date FROM dim_date
),
base AS (
    SELECT
        dc.customer_key,
        dc.customer_name,
        dc.loyalty_tier,
        DATE_DIFF('day', MAX(dd.full_date), (SELECT as_of_date FROM bounds)) AS recency_days,
        COUNT(DISTINCT f.order_id) AS frequency,
        SUM(f.line_amount)         AS monetary
    FROM fact_sales f
    JOIN dim_customer dc ON dc.customer_key = f.customer_key
    JOIN dim_date     dd ON dd.date_key     = f.date_key
    WHERE dc.customer_nk <> 0
    GROUP BY 1, 2, 3
),
scored AS (
    SELECT
        *,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_band,  -- recency nhỏ -> band cao
        NTILE(4) OVER (ORDER BY frequency)         AS f_band,
        NTILE(4) OVER (ORDER BY monetary)          AS m_band
    FROM base
)
SELECT
    customer_key,
    customer_name,
    loyalty_tier,
    recency_days,
    frequency,
    monetary,
    r_band, f_band, m_band,
    (r_band + f_band + m_band)                          AS rfm_sum,
    CAST(r_band AS VARCHAR) || CAST(f_band AS VARCHAR)
        || CAST(m_band AS VARCHAR)                      AS rfm_score,
    CASE
        WHEN r_band >= 3 AND f_band >= 3 AND m_band >= 3 THEN 'VIP'
        WHEN r_band >= 3 AND f_band >= 2                 THEN 'Trung thành'
        WHEN r_band <= 2 AND f_band >= 3                 THEN 'Nguy cơ rời bỏ'
        ELSE 'Thông thường'
    END                                                 AS segment
FROM scored;

-- 3.4 Basket size theo cửa hàng (số mặt hàng trung bình / đơn)
CREATE OR REPLACE TABLE mart_basket_size AS
SELECT
    ds.store_key,
    ds.store_name,
    COUNT(DISTINCT f.order_id)               AS orders,
    COUNT(*)                                 AS line_items,
    COUNT(*) * 1.0 / COUNT(DISTINCT f.order_id) AS avg_basket_size
FROM fact_sales f
JOIN dim_store ds ON ds.store_key = f.store_key
GROUP BY 1, 2;
