-- =====================================================================
-- ClickHouse - DIMENSIONS (star schema) cho SiêuThịMini
-- =====================================================================
-- Dim dùng MergeTree, ORDER BY surrogate key. Dim nhỏ -> không cần partition.
-- Surrogate key (*_key) là khoá nhân tạo; natural key (*_nk) là khoá nguồn.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS sieuthimini;

-- ----- dim_store -----
CREATE TABLE IF NOT EXISTS sieuthimini.dim_store
(
    store_key   UInt32,
    store_nk    UInt32,
    store_name  String,
    city        String,
    region      String
)
ENGINE = MergeTree
ORDER BY store_key;

-- ----- dim_product -----
CREATE TABLE IF NOT EXISTS sieuthimini.dim_product
(
    product_key  UInt32,
    product_nk   UInt32,
    product_name String,
    category     LowCardinality(String),
    list_price   UInt32
)
ENGINE = MergeTree
ORDER BY product_key;

-- ----- dim_customer (gồm member 'Khách vãng lai' nk=0) -----
CREATE TABLE IF NOT EXISTS sieuthimini.dim_customer
(
    customer_key  UInt32,
    customer_nk   UInt32,
    customer_name String,
    loyalty_tier  LowCardinality(String)
)
ENGINE = MergeTree
ORDER BY customer_key;

-- ----- dim_employee -----
CREATE TABLE IF NOT EXISTS sieuthimini.dim_employee
(
    employee_key  UInt32,
    employee_nk   UInt32,
    employee_name String,
    role          LowCardinality(String),
    store_nk      UInt32
)
ENGINE = MergeTree
ORDER BY employee_key;

-- ----- dim_date -----
CREATE TABLE IF NOT EXISTS sieuthimini.dim_date
(
    date_key    UInt32,        -- YYYYMMDD
    full_date   Date,
    year        UInt16,
    month       UInt8,
    day         UInt8,
    day_of_week UInt8,
    is_weekend  UInt8
)
ENGINE = MergeTree
ORDER BY date_key;
