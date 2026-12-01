# Sales Performance & Business Insights

An end-to-end sales analytics project on the Tableau **Sample Superstore** dataset: a reproducible Python pipeline, SQLite queries that independently reproduce every key metric, two notebooks, charts, a findings report and an automated test suite.

The goal is a project a beginner analyst can fully explain: every number below is produced by code in this repository and cross-checked two ways (pandas and SQL).

## Business questions

1. What are total sales, profit, orders, customers and profit margin?
2. How do sales and profit change monthly and yearly?
3. Which categories and sub-categories perform best and worst?
4. Which regions are strongest and weakest?
5. Which products have high sales but weak or negative profit?
6. How are discount levels associated with profit and profitability?
7. How do sales leaders differ from profit leaders?
8. What practical actions does the evidence justify?

## Dataset

| Item | Detail |
|---|---|
| Source | Tableau *Sample - Superstore*, via a GitHub mirror ([vibhor98/Time-Series-Forecasting-of-Superstore-dataset](https://github.com/vibhor98/Time-Series-Forecasting-of-Superstore-dataset), file `Superstore.xls`, retrieved 2026-11-27) |
| Edition | 2014-01-03 to 2017-12-30, 9,994 rows, 21 columns (sheets: Orders, Returns, People) |
| Grain | **One row = one order line** (a product within an order). `Order ID` repeats across lines, so orders are counted with `COUNT(DISTINCT Order ID)`, never by rows |
| Verified | Cross-checked against a second GitHub mirror (identical row count, date range, sales and profit totals). Equality with Tableau's *current* download is **not** verified |
| Currency | Not documented in the source, so amounts are plain numbers without a currency symbol |
| Redistribution | The mirror has no license file, so the raw file is **not committed**. See [`data/raw/README.md`](data/raw/README.md) for the exact URL, SHA-256 hash and download command |

Columns: Row ID, Order ID, Order/Ship Date, Ship Mode, Customer ID/Name, Segment, Country, City, State, Postal Code, Region, Product ID/Name, Category, Sub-Category, Sales, Quantity, Discount, Profit.

### Data-quality decisions

Full table: [`outputs/reports/data_quality_report.md`](outputs/reports/data_quality_report.md). No rows are removed or imputed.

| Issue | Rows | Decision |
|---|---:|---|
| Missing values | 0 | Pipeline fails loudly if any appear (no silent imputation) |
| Exact duplicate line (all fields equal except Row ID) | 1 | **Kept and flagged.** Other orders legitimately repeat a product on separate lines; dropping it would change sales by 0.012%. Sensitivity saved in `outputs/tables/sensitivity_excluding_duplicates.csv` |
| Whitespace in `Product Name` | 16 | Trimmed (would otherwise split identical products) |
| Postal code stored as number (leading zeros lost) | 449 | Restored to 5-character text; not used in KPIs |
| Product ID with more than one name | 32 | Left unchanged; product analysis groups by name (1,850 names vs 1,862 IDs) |
| Negative-profit lines | 1,871 (18.7%) | Kept: real losses, central to the analysis |
| Orders on the Returns sheet | 296 | Sales/profit are **gross of returns** (sheet has no amounts); listed as a limitation |

## Tools and method

Python 3.12, pandas, matplotlib, SQLite (`sqlite3`), python-calamine (Excel reader), pytest, Jupyter (nbclient).

1. **Load and validate** the raw file (schema, types, impossible values) and **clean** it into `data/processed/superstore_clean.csv`. Raw data is never modified.
2. **Analyse in pandas** (`src/metrics.py` is the single source of metric definitions).
3. **Reproduce in SQL**: the cleaned CSV is loaded into SQLite and 14 named queries in `sql/` (CTEs, window functions, `CASE WHEN`, `COUNT(DISTINCT ...)`) are executed.
4. **Reconcile** pandas and SQL programmatically: 10,516 comparisons with tolerances, saved as [`outputs/reports/validation_report.json`](outputs/reports/validation_report.json). The pipeline exits non-zero if any comparison fails.
5. **Chart, report, test.**

### KPI definitions

| KPI | Formula |
|---|---|
| Total Sales | `SUM(Sales)` |
| Total Profit | `SUM(Profit)` |
| Total Orders | `COUNT(DISTINCT Order ID)` |
| Total Customers | `COUNT(DISTINCT Customer ID)` |
| Units Sold | `SUM(Quantity)` |
| Profit Margin (%) | `SUM(Profit) / SUM(Sales) * 100` (aggregate, **not** an average of row margins) |
| Average Order Value | `SUM(Sales) / distinct orders` |
| Average Order Profit | `SUM(Profit) / distinct orders` |

Zero denominators return `NaN` (pandas) or `NULL` (SQL, via `NULLIF`), never a silent zero.

## Results

*(Currency not documented; amounts are plain numbers. Period: 2014-01-03 to 2017-12-30.)*

| KPI | Value |
|---|---:|
| Total sales | 2,297,200.86 |
| Total profit | 286,397.02 |
| Profit margin | 12.47% |
| Total orders | 5,009 |
| Total customers | 793 |
| Units sold | 37,873 |
| Average order value | 458.61 |
| Average order profit | 57.18 |
| Loss-making orders | 1,022 (20.4%) |

| Year | Sales | Profit | Margin |
|---|---:|---:|---:|
| 2014 | 484,247 | 49,544 | 10.2% |
| 2015 | 470,533 | 61,619 | 13.1% |
| 2016 | 609,206 | 81,795 | 13.4% |
| 2017 | 733,215 | 93,439 | 12.7% |

![Monthly sales and profit](outputs/charts/01_monthly_sales_profit_trend.png)

### Findings

The full report, with the method, caveat and next step for each finding, is [`outputs/reports/findings_report.md`](outputs/reports/findings_report.md).

**1. Profit grew more slowly than sales in 2017.** Sales grew 20.4% but profit 14.2%, so the margin eased from 13.4% to 12.7%. Q4 carries 37-39% of each year's sales.

**2. Furniture is 32.3% of sales but 6.4% of profit.** Margin is 2.5% (Technology 17.4%, Office Supplies 17.0%). Tables (-17,725), Bookcases (-3,473) and Supplies (-1,189) lose money.

![Profit by sub-category](outputs/charts/02_subcategory_profit_losses.png)

**3. Lines discounted above 20% lose money in aggregate.** They are 13.9% of lines and 15.8% of sales, with combined profit of -135,376, while all other lines earn 421,773. All 933 lines discounted 41% or more lost money. Inside 8 of the 9 sub-categories that have any line above 20%, those lines have a negative margin, so this is not just product mix.

| Discount band | Lines | Aggregate margin | Lines with a loss |
|---|---:|---:|---:|
| 0% | 4,798 | 29.5% | 0% |
| 1-19% | 146 | 12.8% | 14% |
| 20% | 3,657 | 11.8% | 14% |
| 21-40% | 460 | -15.3% | 90% |
| 41-60% | 215 | -40.7% | 100% |
| 61-80% | 718 | -122.6% | 100% |

![Discount vs profitability](outputs/charts/04_discount_band_profitability.png)

**4. Sales leaders are often not profit leaders.** The top-5 sub-categories by sales and by profit share only Phones and Binders. Tables is #4 by sales but last (#17) by profit. Of the top 185 products by sales (top 10%), 58 have a margin below 5% and 43 lost money.

![Sales vs profit by sub-category](outputs/charts/05_subcategory_sales_vs_profit.png)

**5. Central has the lowest margin (7.9%) and the heaviest discounting.** 25.8% of Central's sales are on lines discounted above 20%, versus 2.4% in West (margin 14.9%).

![Regional sales and profit](outputs/charts/03_region_sales_profit.png)

### Recommendations (to test, not forecasts)

* Put discounts above 20% behind an approval step, starting with Tables, Machines, Binders and Bookcases, and monitor profit and volume.
* Review pricing, cost and discount rules for Tables and Bookcases.
* Rank products by profit and margin as well as sales; review `outputs/tables/products_high_sales_weak_profit.csv`.
* Start the discount review in Central.

**What the data cannot show:** whether discounts *cause* the losses (discounts may go to already-weak items, and extra volume from discounting is not visible), product cost, or the effect of returns. Discount-band comparisons are associations without significance testing. No savings figures are claimed.

## Installation and usage

```bash
git clone <your-repo-url> sales-performance-insights
cd sales-performance-insights

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt      # add requirements-dev.txt for tests and notebooks

# 1. Get the data (not committed; see data/raw/README.md)
curl -L -o data/raw/Superstore.xls \
  https://raw.githubusercontent.com/vibhor98/Time-Series-Forecasting-of-Superstore-dataset/master/Superstore.xls

# 2. Run the whole pipeline (clean -> SQLite -> analysis -> SQL/pandas reconciliation -> charts -> reports)
python run_analysis.py

# 3. Run the tests
pip install -r requirements-dev.txt
python -m pytest -q

# 4. Run the notebooks (fresh kernel, top to bottom; saves outputs in place)
jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploration.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/02_business_analysis.ipynb
```

Run a single SQL script by hand after step 2: `sqlite3 data/processed/superstore.db < sql/01_kpis.sql`.

`python run_analysis.py --help` lists options (`--raw` for a different file, `--skip-charts`).

## Repository structure

```
.
├── run_analysis.py              # entry point for the full pipeline
├── requirements.txt             # runtime dependencies
├── requirements-dev.txt         # + pytest, notebook execution
├── data/
│   ├── raw/README.md            # source, hash, download command (raw file is git-ignored)
│   └── processed/               # regenerated: clean CSV and SQLite database (git-ignored)
├── src/
│   ├── config.py                # paths and constants
│   ├── loading.py               # read + schema validation
│   ├── cleaning.py              # validation, cleaning, data-quality log
│   ├── metrics.py               # KPI and grouped-metric definitions
│   ├── analysis.py              # builds every analysis table
│   ├── database.py              # SQLite load + SQL script runner
│   ├── validation.py            # pandas vs SQL reconciliation
│   ├── visualization.py         # charts
│   └── report.py                # findings and data-quality reports
├── sql/                         # 01_kpis ... 06_discount_analysis (14 named queries)
├── notebooks/                   # 01_exploration, 02_business_analysis
├── tests/                       # pytest suite
└── outputs/
    ├── charts/                  # 5 PNG charts (200 dpi)
    ├── tables/                  # CSV results
    └── reports/                 # findings, data quality, validation_report.json
```

## Assumptions and limitations

* The dataset is a **sample** dataset, not real company data; conclusions illustrate the method.
* Sales and profit are gross of returns; there are no cost, price-list or discount-policy fields.
* The data came from a third-party mirror with no stated license; its equality with Tableau's current download is unverified.
* Discount analysis is row-weighted and associational, with no significance testing; many products have only a few lines.
* Pipeline monthly checks assume every month in the range has orders (true here). A gap would make the SQL/pandas comparison fail loudly rather than pass silently.
* Tested with Python 3.12, pandas 3.0, numpy 2.5, matplotlib 3.11 (see "Verification" below for other versions).

## What this project demonstrates

* Defining metrics precisely (distinct orders vs rows, aggregate vs average margin) and keeping Python, SQL, charts and docs consistent.
* Investigating data quality and documenting decisions instead of silently deleting or imputing.
* Writing SQL with CTEs, window functions and `CASE WHEN`, and validating it against an independent implementation.
* Checking discount findings against product mix, region and outliers, and stating them as associations.
* Testing: unit tests with isolated synthetic fixtures, golden-value tests on real data, negative tests proving the validator can fail, and chart-fidelity tests.

## Future improvements

* Add significance tests or a regression controlling for sub-category, region and segment.
* Analyse by state/city, customer segment and shipping mode; add customer lifetime value and repeat-purchase views.
* Net out returns if amounts become available; add cost data for margin decomposition.
* Add a continuous-integration workflow and a code license before publishing.

## Verification

Everything below was executed; nothing is assumed.

| Environment | Result |
|---|---|
| Working copy (Python 3.12, pandas 3.0.6, numpy 2.5.4, matplotlib 3.11.2) | `python run_analysis.py` exit 0 with 10,516 / 10,516 SQL-vs-pandas checks passed; `python -m pytest -W error`: **104 passed**; both notebooks executed from fresh kernels with 0 error outputs |
| Fresh `git clone` + new virtualenv from `requirements-dev.txt` (pandas 3.1.1, numpy 2.5.5, matplotlib 3.11.2, python-calamine 0.10.0), then the commands in *Installation and usage* | Pipeline exit 0 with no warnings and outputs identical to the working copy; **103 passed, 1 skipped** (an optional scipy cross-check that skips when scipy is absent); notebooks executed on that venv's own interpreter |
| Minimum declared versions (pandas 2.2.0, numpy 1.26.4, matplotlib 3.8.0, python-calamine 0.2.0) | Pipeline exit 0 with identical KPIs; 101 passed, 1 skipped, 2 deselected (notebook execution needs Jupyter). Warnings there come from those old library versions, not from project code |

The test suite was also checked with injected bugs (distinct orders counted as rows, margin averaged per row, a wrong SQL `COUNT`, an off-by-one discount band, silent duplicate removal, a lost gap-fill, a chart plotting the wrong column); each was caught.

**Not verified:** Windows and macOS, Python versions other than 3.12, pandas 2.3.x, and equality of the data mirror with Tableau's current download.

