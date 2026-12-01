"""KPI and grouped-metric definitions (single source of truth for pandas results).

Definitions
-----------
Total Sales          = SUM(sales)
Total Profit         = SUM(profit)
Total Orders         = number of DISTINCT order_id (not row count)
Total Customers      = number of DISTINCT customer_id
Units Sold           = SUM(quantity)
Profit Margin (%)    = SUM(profit) / SUM(sales) * 100   (aggregate, not an average of row margins)
Average Order Value  = SUM(sales)  / distinct orders
Average Order Profit = SUM(profit) / distinct orders
Zero denominators return NaN (never an error and never a silent 0).
"""
import math

import numpy as np
import pandas as pd

from src import config


def safe_divide(numerator, denominator):
    """Divide, returning NaN when the denominator is zero or missing.

    Works on scalars, on pandas Series, and on a Series divided by a scalar.
    """
    num_is_pd = isinstance(numerator, (pd.Series, pd.DataFrame))
    den_is_pd = isinstance(denominator, (pd.Series, pd.DataFrame))
    if den_is_pd:
        return numerator / denominator.where(denominator != 0)
    if denominator is None or pd.isna(denominator) or denominator == 0:
        return numerator * float("nan") if num_is_pd else float("nan")
    return numerator / denominator


def assign_discount_band(discount_pct: pd.Series) -> pd.Categorical:
    """Map whole-number discount percent to an ordered band label."""
    p = discount_pct
    labels = np.select(
        [p == 0, p < 20, p == 20, p <= 40, p <= 60, p <= 80],
        ["0%", "1-19%", "20%", "21-40%", "41-60%", "61-80%"],
        default="81-100%",
    )
    return pd.Categorical(labels, categories=config.DISCOUNT_BAND_ORDER, ordered=True)


def compute_kpis(df: pd.DataFrame) -> dict:
    """Headline KPIs for any slice of the cleaned data (empty slices are handled)."""
    orders = int(df["order_id"].nunique())
    sales = float(df["sales"].sum())
    profit = float(df["profit"].sum())
    return {
        "row_count": int(len(df)),
        "total_sales": sales,
        "total_profit": profit,
        "total_orders": orders,
        "total_customers": int(df["customer_id"].nunique()),
        "units_sold": int(df["quantity"].sum()),
        "profit_margin_pct": safe_divide(profit, sales) * 100,
        "avg_order_value": safe_divide(sales, orders),
        "avg_order_profit": safe_divide(profit, orders),
        "period_start": df["order_date"].min().strftime("%Y-%m-%d") if len(df) else None,
        "period_end": df["order_date"].max().strftime("%Y-%m-%d") if len(df) else None,
    }


def order_level_summary(df: pd.DataFrame) -> dict:
    """Order-level view: totals per Order ID, then how many orders lost money."""
    per_order = df.groupby("order_id").agg(order_sales=("sales", "sum"), order_profit=("profit", "sum"))
    n = len(per_order)
    return {
        "total_orders": int(n),
        "avg_order_value": float(per_order["order_sales"].mean()) if n else float("nan"),
        "avg_order_profit": float(per_order["order_profit"].mean()) if n else float("nan"),
        "loss_making_orders": int((per_order["order_profit"] < 0).sum()),
        "loss_making_order_pct": safe_divide(int((per_order["order_profit"] < 0).sum()), n) * 100,
    }


def summarize(df: pd.DataFrame, by) -> pd.DataFrame:
    """Aggregate metrics per group.

    `orders` counts DISTINCT orders inside each group; an order spanning several
    groups (e.g. several categories) is counted in each, so group order counts
    can add up to more than the overall total.
    """
    by = [by] if isinstance(by, str) else list(by)
    g = df.groupby(by, observed=True, sort=True).agg(
        rows=("row_id", "count"),
        orders=("order_id", "nunique"),
        units=("quantity", "sum"),
        sales=("sales", "sum"),
        profit=("profit", "sum"),
        loss_rows=("is_loss_row", "sum"),
    ).reset_index()
    g["profit_margin_pct"] = safe_divide(g["profit"], g["sales"]) * 100
    g["loss_row_pct"] = safe_divide(g["loss_rows"], g["rows"]) * 100
    g["sales_share_pct"] = safe_divide(g["sales"], df["sales"].sum()) * 100
    g["profit_share_pct"] = safe_divide(g["profit"], df["profit"].sum()) * 100
    return g


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Monthly totals over the full calendar range (months without orders appear as zeros)."""
    m = summarize(df, "year_month").set_index("year_month")
    full = pd.period_range(df["order_date"].min(), df["order_date"].max(), freq="M").strftime("%Y-%m")
    m = m.reindex(full)
    for col in ["rows", "orders", "units", "sales", "profit", "loss_rows"]:
        m[col] = m[col].fillna(0)
    m["profit_margin_pct"] = safe_divide(m["profit"], m["sales"]) * 100
    m["sales_mom_pct"] = m["sales"].pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan) * 100
    m["cumulative_profit"] = m["profit"].cumsum()
    m.index.name = "year_month"
    return m[["rows", "orders", "units", "sales", "profit", "profit_margin_pct",
              "sales_mom_pct", "cumulative_profit"]].reset_index()


def yearly_trend(df: pd.DataFrame) -> pd.DataFrame:
    y = summarize(df, "order_year")[["order_year", "rows", "orders", "units", "sales", "profit", "profit_margin_pct"]]
    y["sales_yoy_pct"] = y["sales"].pct_change(fill_method=None) * 100
    y["profit_yoy_pct"] = y["profit"].pct_change(fill_method=None) * 100
    return y


def product_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per-product totals (grouped by product name) with sales and profit ranks."""
    p = summarize(df, "product_name")[["product_name", "rows", "orders", "units", "sales", "profit",
                                       "profit_margin_pct", "loss_rows"]]
    p["avg_discount_pct"] = df.groupby("product_name")["discount_pct"].mean().reindex(p["product_name"]).to_numpy()
    p = p.sort_values(["sales", "product_name"], ascending=[False, True]).reset_index(drop=True)
    p["sales_rank"] = np.arange(1, len(p) + 1)
    p["profit_rank"] = p["profit"].rank(ascending=False, method="first").astype(int)
    return p


def high_sales_weak_profit(products: pd.DataFrame) -> pd.DataFrame:
    """Products in the top 10% by sales whose aggregate margin is below WEAK_MARGIN_PCT."""
    n = len(products)
    top_n = -(-n // config.TOP_SALES_DIVISOR)  # integer ceiling
    top = products.sort_values(["sales", "product_name"], ascending=[False, True]).head(top_n)
    weak = top[top["profit_margin_pct"] < config.WEAK_MARGIN_PCT].copy()
    weak["negative_profit"] = weak["profit"] < 0
    return weak


def discount_band_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate metrics per discount band (observed bands only, in band order)."""
    b = summarize(df, "discount_band")
    b["discount_band"] = pd.Categorical(b["discount_band"], categories=config.DISCOUNT_BAND_ORDER, ordered=True)
    return b.sort_values("discount_band").reset_index(drop=True).astype({"discount_band": str})


def discount_band_by(df: pd.DataFrame, other: str) -> pd.DataFrame:
    """Discount band summary within each level of another field (controls for mix)."""
    t = summarize(df, [other, "discount_band"])
    t["discount_band"] = pd.Categorical(t["discount_band"], categories=config.DISCOUNT_BAND_ORDER, ordered=True)
    return t.sort_values([other, "discount_band"]).astype({"discount_band": str}).reset_index(drop=True)[
        [other, "discount_band", "rows", "sales", "profit", "profit_margin_pct", "loss_row_pct"]]


def discount_outlier_sensitivity(df: pd.DataFrame, n_rows: int = config.OUTLIER_LOSS_ROWS) -> pd.DataFrame:
    """Band margins with and without the n largest single-row losses."""
    worst = df.nsmallest(n_rows, "profit").index
    all_rows = discount_band_summary(df)[["discount_band", "rows", "sales", "profit", "profit_margin_pct"]]
    trimmed = discount_band_summary(df.drop(index=worst))[["discount_band", "rows", "sales", "profit", "profit_margin_pct"]]
    out = all_rows.merge(trimmed, on="discount_band", suffixes=("_all", "_excl_top_losses"))
    return out


def spearman(x: pd.Series, y: pd.Series) -> float:
    """Spearman rank correlation = Pearson correlation of average ranks (no scipy needed)."""
    return float(x.rank(method="average").corr(y.rank(method="average")))


def discount_correlation(df: pd.DataFrame) -> pd.DataFrame:
    """Row-level Spearman rank correlations (association only, not causation)."""
    row_margin = safe_divide(df["profit"], df["sales"]) * 100
    return pd.DataFrame([
        {"pair": "discount vs row-level profit margin", "spearman_rho": spearman(df["discount"], row_margin), "n_rows": len(df)},
        {"pair": "discount vs row-level profit", "spearman_rho": spearman(df["discount"], df["profit"]), "n_rows": len(df)},
    ])
