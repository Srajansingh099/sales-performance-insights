-- Product profitability (grouped by product_name; see README for the Product ID caveat).

-- name: product_performance
SELECT
    product_name,
    COUNT(*)                 AS rows,
    COUNT(DISTINCT order_id) AS orders,
    SUM(sales)               AS sales,
    SUM(profit)              AS profit,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0) AS profit_margin_pct
FROM orders
GROUP BY product_name
ORDER BY sales DESC, product_name ASC;

-- name: high_sales_weak_profit
-- "High sales" = top 10% of products by sales (ceil(n/10)); "weak profit" = margin < 5%.
WITH product_totals AS (
    SELECT product_name, SUM(sales) AS sales, SUM(profit) AS profit
    FROM orders
    GROUP BY product_name
),
ranked AS (
    SELECT
        product_name, sales, profit,
        ROW_NUMBER() OVER (ORDER BY sales DESC, product_name ASC) AS sales_rank,
        COUNT(*) OVER ()                                          AS n_products
    FROM product_totals
)
SELECT
    product_name, sales, profit,
    profit * 100.0 / NULLIF(sales, 0) AS profit_margin_pct,
    sales_rank,
    CASE WHEN profit < 0 THEN 1 ELSE 0 END AS negative_profit
FROM ranked
WHERE sales_rank <= (n_products + 9) / 10
  AND profit * 100.0 / NULLIF(sales, 0) < 5.0
ORDER BY sales DESC, product_name ASC;

-- name: top10_products_by_profit
SELECT
    product_name,
    SUM(sales)  AS sales,
    SUM(profit) AS profit,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0) AS profit_margin_pct
FROM orders
GROUP BY product_name
ORDER BY profit DESC, product_name ASC
LIMIT 10;
