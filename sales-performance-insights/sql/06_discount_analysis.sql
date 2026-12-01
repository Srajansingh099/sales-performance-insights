-- Discount analysis. Bands use whole-number discount percent and MUST match
-- src/metrics.assign_discount_band:  0% | 1-19% | 20% | 21-40% | 41-60% | 61-80% | 81-100%
-- All figures are aggregates over order lines (row-weighted counts, summed sales/profit).
-- `orders` counts distinct orders having at least one line in the band, so an order can
-- appear in several bands. These are associations, not causal effects.

-- name: discount_band_summary
WITH banded AS (
    SELECT
        CASE
            WHEN pct = 0  THEN '0%'
            WHEN pct < 20 THEN '1-19%'
            WHEN pct = 20 THEN '20%'
            WHEN pct <= 40 THEN '21-40%'
            WHEN pct <= 60 THEN '41-60%'
            WHEN pct <= 80 THEN '61-80%'
            ELSE '81-100%'
        END AS discount_band,
        order_id, quantity, sales, profit, is_loss_row
    FROM (SELECT *, CAST(ROUND(discount * 100) AS INTEGER) AS pct FROM orders)
)
SELECT
    discount_band,
    COUNT(*)                 AS rows,
    COUNT(DISTINCT order_id) AS orders,
    SUM(quantity)            AS units,
    SUM(sales)               AS sales,
    SUM(profit)              AS profit,
    SUM(is_loss_row)         AS loss_rows,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0)    AS profit_margin_pct,
    SUM(is_loss_row) * 100.0 / NULLIF(COUNT(*), 0) AS loss_row_pct,
    SUM(sales)  * 100.0 / NULLIF(SUM(SUM(sales))  OVER (), 0) AS sales_share_pct,
    SUM(profit) * 100.0 / NULLIF(SUM(SUM(profit)) OVER (), 0) AS profit_share_pct
FROM banded
GROUP BY discount_band
ORDER BY CASE discount_band
    WHEN '0%' THEN 1 WHEN '1-19%' THEN 2 WHEN '20%' THEN 3 WHEN '21-40%' THEN 4
    WHEN '41-60%' THEN 5 WHEN '61-80%' THEN 6 ELSE 7 END;

-- name: discount_band_by_category
-- Same bands within each category, to check whether the pattern is just product mix.
WITH banded AS (
    SELECT
        CASE
            WHEN pct = 0  THEN '0%'
            WHEN pct < 20 THEN '1-19%'
            WHEN pct = 20 THEN '20%'
            WHEN pct <= 40 THEN '21-40%'
            WHEN pct <= 60 THEN '41-60%'
            WHEN pct <= 80 THEN '61-80%'
            ELSE '81-100%'
        END AS discount_band,
        category, sales, profit, is_loss_row
    FROM (SELECT *, CAST(ROUND(discount * 100) AS INTEGER) AS pct FROM orders)
)
SELECT
    category, discount_band,
    COUNT(*)    AS rows,
    SUM(sales)  AS sales,
    SUM(profit) AS profit,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0)    AS profit_margin_pct,
    SUM(is_loss_row) * 100.0 / NULLIF(COUNT(*), 0) AS loss_row_pct
FROM banded
GROUP BY category, discount_band
ORDER BY category, CASE discount_band
    WHEN '0%' THEN 1 WHEN '1-19%' THEN 2 WHEN '20%' THEN 3 WHEN '21-40%' THEN 4
    WHEN '41-60%' THEN 5 WHEN '61-80%' THEN 6 ELSE 7 END;

-- name: discount_band_by_region
WITH banded AS (
    SELECT
        CASE
            WHEN pct = 0  THEN '0%'
            WHEN pct < 20 THEN '1-19%'
            WHEN pct = 20 THEN '20%'
            WHEN pct <= 40 THEN '21-40%'
            WHEN pct <= 60 THEN '41-60%'
            WHEN pct <= 80 THEN '61-80%'
            ELSE '81-100%'
        END AS discount_band,
        region, sales, profit, is_loss_row
    FROM (SELECT *, CAST(ROUND(discount * 100) AS INTEGER) AS pct FROM orders)
)
SELECT
    region, discount_band,
    COUNT(*)    AS rows,
    SUM(sales)  AS sales,
    SUM(profit) AS profit,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0)    AS profit_margin_pct,
    SUM(is_loss_row) * 100.0 / NULLIF(COUNT(*), 0) AS loss_row_pct
FROM banded
GROUP BY region, discount_band
ORDER BY region, CASE discount_band
    WHEN '0%' THEN 1 WHEN '1-19%' THEN 2 WHEN '20%' THEN 3 WHEN '21-40%' THEN 4
    WHEN '41-60%' THEN 5 WHEN '61-80%' THEN 6 ELSE 7 END;
