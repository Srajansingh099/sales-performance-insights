-- Overall KPIs. Table: orders (one row per order line; Order ID repeats across lines).
-- Run all scripts with:  python run_analysis.py
-- Or one at a time:      sqlite3 data/processed/superstore.db < sql/01_kpis.sql
-- Currency is not documented in the source, so amounts are plain numbers.

-- name: overall_kpis
SELECT
    COUNT(*)                                              AS row_count,
    SUM(sales)                                            AS total_sales,
    SUM(profit)                                           AS total_profit,
    COUNT(DISTINCT order_id)                              AS total_orders,
    COUNT(DISTINCT customer_id)                           AS total_customers,
    SUM(quantity)                                         AS units_sold,
    SUM(profit) * 100.0 / NULLIF(SUM(sales), 0)           AS profit_margin_pct,
    SUM(sales)  * 1.0   / NULLIF(COUNT(DISTINCT order_id), 0) AS avg_order_value,
    SUM(profit) * 1.0   / NULLIF(COUNT(DISTINCT order_id), 0) AS avg_order_profit,
    MIN(order_date)                                       AS period_start,
    MAX(order_date)                                       AS period_end
FROM orders;

-- name: order_level_kpis
-- CTE: collapse lines to one row per order first, then average across orders.
WITH order_totals AS (
    SELECT order_id, SUM(sales) AS order_sales, SUM(profit) AS order_profit
    FROM orders
    GROUP BY order_id
)
SELECT
    COUNT(*)                                              AS total_orders,
    AVG(order_sales)                                      AS avg_order_value,
    AVG(order_profit)                                     AS avg_order_profit,
    SUM(CASE WHEN order_profit < 0 THEN 1 ELSE 0 END)     AS loss_making_orders,
    SUM(CASE WHEN order_profit < 0 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0) AS loss_making_order_pct
FROM order_totals;
