-- Occupancy proxy = tổng số đêm bán / capacity (item hiện hành).
WITH sold AS (
    SELECT
        COALESCE(hotel_id, tour_id) AS item_id,
        SUM(nights) AS nights_sold
    FROM silver_bookings
    WHERE status = 'confirmed'
    GROUP BY COALESCE(hotel_id, tour_id)
),
inv AS (
    SELECT item_id, name, destination, capacity
    FROM silver_inventory
    WHERE is_current = TRUE
)
SELECT
    inv.item_id,
    inv.name,
    inv.destination,
    inv.capacity,
    COALESCE(sold.nights_sold, 0) AS nights_sold,
    ROUND(COALESCE(sold.nights_sold, 0) * 100.0 / inv.capacity, 2) AS occupancy_pct
FROM inv
LEFT JOIN sold ON inv.item_id = sold.item_id
ORDER BY inv.item_id
