-- GMV (chỉ booking confirmed) theo điểm đến và tháng đặt.
SELECT
    destination,
    booked_month,
    SUM(amount_vnd) AS gmv_vnd
FROM silver_bookings
WHERE status = 'confirmed'
GROUP BY destination, booked_month
ORDER BY destination, booked_month
