-- Phân bố sentiment của đánh giá.
SELECT
    sentiment,
    COUNT(*) AS n_reviews
FROM silver_reviews
GROUP BY sentiment
ORDER BY sentiment
