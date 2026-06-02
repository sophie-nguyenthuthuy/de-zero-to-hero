-- Top tour theo doanh thu (chỉ booking confirmed, product_type = 'tour').
WITH rev AS (
    SELECT
        tour_id AS item_id,
        SUM(amount_vnd) AS revenue_vnd
    FROM silver_bookings
    WHERE status = 'confirmed' AND product_type = 'tour'
    GROUP BY tour_id
)
SELECT
    rev.item_id,
    inv.name,
    inv.destination,
    rev.revenue_vnd
FROM rev
LEFT JOIN (
    SELECT item_id, name, destination
    FROM silver_inventory
    WHERE is_current = TRUE
) inv ON rev.item_id = inv.item_id
ORDER BY rev.revenue_vnd DESC
LIMIT 5
