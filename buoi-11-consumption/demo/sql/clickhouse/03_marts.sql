-- =====================================================================
-- ClickHouse - MARTS (pre-aggregation bằng AggregatingMergeTree + MV)
-- =====================================================================
-- Mô hình: mỗi mart = 1 bảng đích (AggregatingMergeTree, lưu state aggregate)
-- + 1 materialized view tự cập nhật khi INSERT vào fact_sales.
-- Truy vấn đọc mart phải -Merge các state. Đây là cách ClickHouse
-- "tính sẵn" doanh thu/đếm để dashboard trả lời tức thì ở quy mô lớn.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 3.1 Doanh thu theo NGÀY x CỬA HÀNG x NGÀNH HÀNG
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sieuthimini.mart_daily_sales
(
    order_date   Date,
    store_key    UInt32,
    category     LowCardinality(String),
    orders_state AggregateFunction(uniq, String),
    units_state  AggregateFunction(sum, UInt16),
    revenue_state AggregateFunction(sum, UInt64)
)
ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(order_date)
ORDER BY (order_date, store_key, category);

CREATE MATERIALIZED VIEW IF NOT EXISTS sieuthimini.mv_daily_sales
TO sieuthimini.mart_daily_sales AS
SELECT
    dd.full_date AS order_date,
    f.store_key  AS store_key,
    dp.category  AS category,
    uniqState(f.order_id)     AS orders_state,
    sumState(f.quantity)      AS units_state,
    sumState(f.line_amount)   AS revenue_state
FROM sieuthimini.fact_sales AS f
INNER JOIN sieuthimini.dim_date    AS dd ON dd.date_key    = f.date_key
INNER JOIN sieuthimini.dim_product AS dp ON dp.product_key = f.product_key
GROUP BY order_date, store_key, category;

-- Truy vấn đọc (ví dụ trong Metabase):
--   SELECT order_date, store_key, category,
--          uniqMerge(orders_state)   AS orders,
--          sumMerge(units_state)     AS units,
--          sumMerge(revenue_state)   AS revenue,
--          sumMerge(revenue_state) / uniqMerge(orders_state) AS aov
--   FROM sieuthimini.mart_daily_sales
--   GROUP BY order_date, store_key, category;

-- ---------------------------------------------------------------------
-- 3.2 Top sản phẩm theo doanh thu
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sieuthimini.mart_top_products
(
    product_key   UInt32,
    product_name  String,
    category      LowCardinality(String),
    units_state   AggregateFunction(sum, UInt16),
    revenue_state AggregateFunction(sum, UInt64)
)
ENGINE = AggregatingMergeTree
ORDER BY product_key;

CREATE MATERIALIZED VIEW IF NOT EXISTS sieuthimini.mv_top_products
TO sieuthimini.mart_top_products AS
SELECT
    f.product_key AS product_key,
    dp.product_name AS product_name,
    dp.category   AS category,
    sumState(f.quantity)    AS units_state,
    sumState(f.line_amount) AS revenue_state
FROM sieuthimini.fact_sales AS f
INNER JOIN sieuthimini.dim_product AS dp ON dp.product_key = f.product_key
GROUP BY product_key, product_name, category;

-- Truy vấn xếp hạng:
--   SELECT product_name, sumMerge(revenue_state) AS revenue
--   FROM sieuthimini.mart_top_products
--   GROUP BY product_key, product_name
--   ORDER BY revenue DESC LIMIT 10;

-- ---------------------------------------------------------------------
-- 3.3 RFM khách hàng (mart truy vấn trực tiếp - không pre-agg state vì cần window)
-- ---------------------------------------------------------------------
-- RFM cần NTILE/window nên để dạng VIEW tính khi đọc (dữ liệu KH loyalty nhỏ).
CREATE VIEW IF NOT EXISTS sieuthimini.mart_customer_rfm AS
WITH
    (SELECT max(full_date) FROM sieuthimini.dim_date) AS as_of_date
SELECT
    customer_key,
    customer_name,
    loyalty_tier,
    recency_days,
    frequency,
    monetary,
    rfm_score,
    multiIf(
        r_band >= 3 AND f_band >= 3 AND m_band >= 3, 'VIP',
        r_band >= 3 AND f_band >= 2, 'Trung thành',
        r_band <= 2 AND f_band >= 3, 'Nguy cơ rời bỏ',
        'Thông thường'
    ) AS segment
FROM
(
    SELECT
        customer_key, customer_name, loyalty_tier,
        recency_days, frequency, monetary,
        toInt32(ceil(4.0 * (rn_r) / cnt))  AS r_band,
        toInt32(ceil(4.0 * (rn_f) / cnt))  AS f_band,
        toInt32(ceil(4.0 * (rn_m) / cnt))  AS m_band,
        concat(toString(r_band), toString(f_band), toString(m_band)) AS rfm_score
    FROM
    (
        SELECT
            *,
            row_number() OVER (ORDER BY recency_days DESC) AS rn_r,
            row_number() OVER (ORDER BY frequency ASC)     AS rn_f,
            row_number() OVER (ORDER BY monetary ASC)      AS rn_m,
            count() OVER ()                                AS cnt
        FROM
        (
            SELECT
                dc.customer_key   AS customer_key,
                dc.customer_name  AS customer_name,
                dc.loyalty_tier   AS loyalty_tier,
                dateDiff('day', max(dd.full_date), as_of_date) AS recency_days,
                uniq(f.order_id)  AS frequency,
                sum(f.line_amount) AS monetary
            FROM sieuthimini.fact_sales AS f
            INNER JOIN sieuthimini.dim_customer AS dc ON dc.customer_key = f.customer_key
            INNER JOIN sieuthimini.dim_date     AS dd ON dd.date_key     = f.date_key
            WHERE dc.customer_nk != 0
            GROUP BY customer_key, customer_name, loyalty_tier
        )
    )
);

-- ---------------------------------------------------------------------
-- 3.4 Basket size theo cửa hàng
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sieuthimini.mart_basket_size
(
    store_key      UInt32,
    orders_state   AggregateFunction(uniq, String),
    lines_state    AggregateFunction(count)
)
ENGINE = AggregatingMergeTree
ORDER BY store_key;

CREATE MATERIALIZED VIEW IF NOT EXISTS sieuthimini.mv_basket_size
TO sieuthimini.mart_basket_size AS
SELECT
    f.store_key AS store_key,
    uniqState(f.order_id) AS orders_state,
    countState()          AS lines_state
FROM sieuthimini.fact_sales AS f
GROUP BY store_key;

-- Truy vấn:
--   SELECT store_key,
--          countMerge(lines_state) / uniqMerge(orders_state) AS avg_basket_size
--   FROM sieuthimini.mart_basket_size GROUP BY store_key;
