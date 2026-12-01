# Data quality report

Cleaned rows: 9,994 (no rows were removed). Columns: 29 (21 original, renamed to snake_case, plus derived fields).

| # | Issue | Rows | Impact | Decision |
|---:|---|---:|---|---|
| 1 | Leading/trailing whitespace in 'Product Name' | 16 | Identical items could be grouped separately. | Trimmed whitespace; text otherwise unchanged. |
| 2 | Postal Code stored as a number (leading zeros lost) | 449 | Postal codes are identifiers, not quantities; 4-digit codes are invalid ZIPs. | Converted to 5-character text with leading zeros restored. Not used in KPIs. |
| 3 | Exact duplicate rows (all fields identical except Row ID) | 1 | Would remove 281.37 sales and -12.06 profit if dropped (0.012% of sales). | KEPT and flagged (is_exact_duplicate). Other orders legitimately repeat a product on separate lines, so a repeated line is not proof of an entry error. KPI sensitivity without it is reported in outputs/tables/sensitivity_excluding_duplicates.csv. |
| 4 | Product ID maps to more than one Product Name | 32 | Product-level totals depend on whether you group by ID or by name. | Left unchanged. Product analysis groups by Product Name (what a reader recognises); 1850 distinct names vs 1862 distinct IDs. |
| 5 | Check: each Order ID has a single customer, order date, ship mode and state | 0 | Confirms the grain (one row per order line; Order ID repeats across lines). | No action needed (check passed). |
| 6 | Negative-profit rows | 1,871 | 18.7% of rows; they reduce total profit and are central to the analysis. | KEPT. These are real loss-making lines, not errors (see discount analysis). |
| 7 | Zero-profit rows | 65 | Negligible effect on totals. | KEPT. |
| 8 | Extreme sales values (above Q3 + 3*IQR) | 668 | Max single-row sales is 22,638.48; a few large lines move totals and margins. | KEPT. Outlier sensitivity is checked in the discount analysis. |
| 9 | Orders listed on the Returns sheet | 296 | These orders hold 7.9% of sales. Sales and profit here are gross of returns. | Not adjusted: the Returns sheet has no amounts, only order IDs. Listed as a limitation. |
| 10 | Currency not documented | 0 | The source documentation does not state a currency. | Amounts are reported as plain numbers without a currency symbol. |

Derived fields: `order_year`, `order_month`, `year_month`, `ship_days`, `discount_pct`, `discount_band`, `is_loss_row`, `is_exact_duplicate`.
