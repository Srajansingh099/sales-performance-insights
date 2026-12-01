-- Category and sub-category performance.
-- `orders` = DISTINCT orders inside each group; an order with lines in several
-- groups is counted in each, so group order counts can exceed the overall total.

-- name: category_performance
SELECT
    category,
    COUNT(*)                                              AS rows,
    COUNT(DISTINCT order_id)                              AS orders,
    SUM(quantity)                                         AS units,
    SUM(sales)                                            AS sales,
    SUM(profit)                                           AS profit,
    SUM(is_loss_row)                                      AS loss_rows,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0)           AS profit_margin_pct,
    SUM(is_loss_row) * 100.0 / NULLIF(COUNT(*), 0)        AS loss_row_pct,
    SUM(sales)  * 100.0 / NULLIF(SUM(SUM(sales))  OVER (), 0) AS sales_share_pct,
    SUM(profit) * 100.0 / NULLIF(SUM(SUM(profit)) OVER (), 0) AS profit_share_pct
FROM orders
GROUP BY category
ORDER BY category;

-- name: subcategory_performance
-- Window functions rank sub-categories by sales and by profit; a large positive
-- rank_gap means "sells well, earns poorly".
WITH sub AS (
    SELECT
        category, sub_category,
        COUNT(*)                 AS rows,
        COUNT(DISTINCT order_id) AS orders,
        SUM(quantity)            AS units,
        SUM(sales)               AS sales,
        SUM(profit)              AS profit,
        SUM(is_loss_row)         AS loss_rows
    FROM orders
    GROUP BY category, sub_category
)
SELECT
    category, sub_category, rows, orders, units, sales, profit, loss_rows,
    profit * 100.0 / NULLIF(sales, 0)       AS profit_margin_pct,
    loss_rows * 100.0 / NULLIF(rows, 0)     AS loss_row_pct,
    sales  * 100.0 / NULLIF(SUM(sales)  OVER (), 0) AS sales_share_pct,
    profit * 100.0 / NULLIF(SUM(profit) OVER (), 0) AS profit_share_pct,
    RANK() OVER (ORDER BY sales  DESC)      AS sales_rank,
    RANK() OVER (ORDER BY profit DESC)      AS profit_rank,
    RANK() OVER (ORDER BY sales DESC) - RANK() OVER (ORDER BY profit DESC) AS rank_gap_sales_minus_profit
FROM sub
ORDER BY category, sub_category;
