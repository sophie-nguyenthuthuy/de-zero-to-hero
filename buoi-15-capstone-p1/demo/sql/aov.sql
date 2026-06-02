-- Average Order Value = tổng GMV / số booking confirmed.
SELECT
    ROUND(SUM(amount_vnd) * 1.0 / COUNT(*), 2) AS aov_vnd,
    COUNT(*) AS n_orders,
    SUM(amount_vnd) AS gmv_vnd
FROM silver_bookings
WHERE status = 'confirmed'
