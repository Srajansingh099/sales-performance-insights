-- Monthly and yearly trends. year_month is 'YYYY-MM'; order_year is the calendar year
-- of the ORDER date (not the ship date).

-- name: monthly_trend
WITH monthly AS (
    SELECT
        year_month,
        COUNT(DISTINCT order_id) AS orders,
        SUM(sales)               AS sales,
        SUM(profit)              AS profit
    FROM orders
    GROUP BY year_month
)
SELECT
    year_month, orders, sales, profit,
    profit * 100.0 / NULLIF(sales, 0) AS profit_margin_pct,
    (sales - LAG(sales) OVER (ORDER BY year_month)) * 100.0
        / NULLIF(LAG(sales) OVER (ORDER BY year_month), 0) AS sales_mom_pct,
    SUM(profit) OVER (ORDER BY year_month)                 AS cumulative_profit
FROM monthly
ORDER BY year_month;

-- name: yearly_trend
WITH yearly AS (
    SELECT
        order_year,
        COUNT(DISTINCT order_id) AS orders,
        SUM(quantity)            AS units,
        SUM(sales)               AS sales,
        SUM(profit)              AS profit
    FROM orders
    GROUP BY order_year
)
SELECT
    order_year, orders, units, sales, profit,
    profit * 100.0 / NULLIF(sales, 0) AS profit_margin_pct,
    (sales  - LAG(sales)  OVER (ORDER BY order_year)) * 100.0 / NULLIF(LAG(sales)  OVER (ORDER BY order_year), 0) AS sales_yoy_pct,
    (profit - LAG(profit) OVER (ORDER BY order_year)) * 100.0 / NULLIF(LAG(profit) OVER (ORDER BY order_year), 0) AS profit_yoy_pct
FROM yearly
ORDER BY order_year;
