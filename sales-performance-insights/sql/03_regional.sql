-- Regional performance.

-- name: region_performance
SELECT
    region,
    COUNT(*)                                              AS rows,
    COUNT(DISTINCT order_id)                              AS orders,
    SUM(quantity)                                         AS units,
    SUM(sales)                                            AS sales,
    SUM(profit)                                           AS profit,
    SUM(is_loss_row)                                      AS loss_rows,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0)           AS profit_margin_pct,
    SUM(is_loss_row) * 100.0 / NULLIF(COUNT(*), 0)        AS loss_row_pct,
    SUM(sales)  * 100.0 / NULLIF(SUM(SUM(sales))  OVER (), 0) AS sales_share_pct,
    SUM(profit) * 100.0 / NULLIF(SUM(SUM(profit)) OVER (), 0) AS profit_share_pct,
    SUM(CASE WHEN discount_pct > 20 THEN sales ELSE 0 END) * 100.0 / NULLIF(SUM(sales), 0)
        AS pct_sales_with_discount_over_20
FROM orders
GROUP BY region
ORDER BY region;

-- name: region_category_margin
-- Region x category: shows whether regional margin differences come from product mix.
WITH rc AS (
    SELECT region, category, SUM(sales) AS sales, SUM(profit) AS profit
    FROM orders
    GROUP BY region, category
)
SELECT
    region, category, sales, profit,
    profit * 100.0 / NULLIF(sales, 0)                          AS profit_margin_pct,
    sales  * 100.0 / NULLIF(SUM(sales) OVER (PARTITION BY region), 0) AS pct_of_region_sales
FROM rc
ORDER BY region, category;
