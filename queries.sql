-- Tables: skus (one row per lens blank), demand (one row per SKU per day, planning history only).

-- name: abc
WITH v AS (
    SELECT s.sku, s.material, s.coating, s.unit_cost, SUM(d.qty) AS units, SUM(d.qty) * s.unit_cost AS value
    FROM demand d JOIN skus s USING (sku) GROUP BY s.sku
), ranked AS (
    SELECT *, SUM(value) OVER (ORDER BY value DESC ROWS UNBOUNDED PRECEDING) * 1.0 / SUM(value) OVER () AS running_share,
           ROW_NUMBER() OVER (ORDER BY value DESC) AS position
    FROM v
)
SELECT sku, material, coating, units, value, position, ROUND(running_share, 4) AS running_share,
       CASE WHEN running_share - 1.0 * value / (SELECT SUM(value) FROM v) < .80 THEN 'A'
            WHEN running_share - 1.0 * value / (SELECT SUM(value) FROM v) < .95 THEN 'B' ELSE 'C' END AS abc
FROM ranked ORDER BY position;

-- name: variability
SELECT sku, COUNT(*) AS days, AVG(qty) AS mean,
       SQRT(AVG(qty * qty) - AVG(qty) * AVG(qty)) AS sd,
       ROUND(SQRT(AVG(qty * qty) - AVG(qty) * AVG(qty)) / AVG(qty), 3) AS cv,
       ROUND(100.0 * AVG(qty = 0), 1) AS zero_days_pct
FROM demand GROUP BY sku ORDER BY sku;

-- name: weekday
SELECT day % 7 AS weekday, ROUND(1.0 * SUM(qty) / COUNT(DISTINCT day), 1) AS units_per_day,
       ROUND(SUM(qty) * 1.0 / COUNT(DISTINCT day) / (SELECT 1.0 * SUM(qty) / COUNT(DISTINCT day) FROM demand), 3) AS factor
FROM demand GROUP BY day % 7 ORDER BY weekday;

