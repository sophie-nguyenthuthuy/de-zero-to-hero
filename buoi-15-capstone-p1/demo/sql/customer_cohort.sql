-- Cohort khách theo tháng đăng ký: số khách + tổng GMV phát sinh.
WITH gmv AS (
    SELECT customer_id, SUM(amount_vnd) AS gmv_vnd
    FROM silver_bookings
    WHERE status = 'confirmed'
    GROUP BY customer_id
)
SELECT
    c.signup_month,
    COUNT(DISTINCT c.customer_id) AS n_customers,
    SUM(COALESCE(gmv.gmv_vnd, 0)) AS gmv_vnd
FROM silver_customers c
LEFT JOIN gmv ON c.customer_id = gmv.customer_id
GROUP BY c.signup_month
ORDER BY c.signup_month
