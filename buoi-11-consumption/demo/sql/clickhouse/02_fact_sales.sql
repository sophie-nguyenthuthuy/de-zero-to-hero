-- =====================================================================
-- ClickHouse - FACT_SALES (grain = 1 line item)
-- =====================================================================
-- Partition theo tháng (toYYYYMM) -> prune tốt cho truy vấn theo thời gian.
-- ORDER BY (date_key, store_key, product_key) -> sort key giúp lọc/aggregation
-- theo ngày + cửa hàng + sản phẩm nhanh (primary index thưa của ClickHouse).
-- =====================================================================

CREATE TABLE IF NOT EXISTS sieuthimini.fact_sales
(
    order_id     String,
    date_key     UInt32,
    store_key    UInt32,
    product_key  UInt32,
    customer_key UInt32,
    employee_key UInt32,
    quantity     UInt16,
    unit_price   UInt32,
    line_amount  UInt64,
    order_month  UInt32 MATERIALIZED toYYYYMM(toDate(parseDateTimeBestEffort(toString(date_key))))
)
ENGINE = MergeTree
PARTITION BY intDiv(date_key, 100)            -- YYYYMM từ YYYYMMDD
ORDER BY (date_key, store_key, product_key);

-- View "làm phẳng" fact + dims (tương đương fact_sales_enriched của DuckDB)
CREATE VIEW IF NOT EXISTS sieuthimini.fact_sales_enriched AS
SELECT
    f.order_id      AS order_id,
    f.quantity      AS quantity,
    f.unit_price    AS unit_price,
    f.line_amount   AS line_amount,
    dd.full_date    AS order_date,
    dd.year         AS year,
    dd.month        AS month,
    dd.is_weekend   AS is_weekend,
    ds.store_key    AS store_key,
    ds.store_name   AS store_name,
    ds.region       AS region,
    dp.product_key  AS product_key,
    dp.product_name AS product_name,
    dp.category     AS category,
    dc.customer_key AS customer_key,
    dc.customer_name AS customer_name,
    dc.loyalty_tier AS loyalty_tier
FROM sieuthimini.fact_sales AS f
INNER JOIN sieuthimini.dim_date     AS dd ON dd.date_key     = f.date_key
INNER JOIN sieuthimini.dim_store    AS ds ON ds.store_key    = f.store_key
INNER JOIN sieuthimini.dim_product  AS dp ON dp.product_key  = f.product_key
INNER JOIN sieuthimini.dim_customer AS dc ON dc.customer_key = f.customer_key;
