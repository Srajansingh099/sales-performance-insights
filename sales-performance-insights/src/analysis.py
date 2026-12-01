"""Build every analysis table from the cleaned data."""
import pandas as pd

from src import metrics


def build_tables(df: pd.DataFrame) -> dict:
    """Return {table_name: DataFrame}. Each is exported to outputs/tables/<name>.csv."""
    kpis = metrics.compute_kpis(df)
    order_level = metrics.order_level_summary(df)
    products = metrics.product_summary(df)
    subcat = metrics.summarize(df, ["category", "sub_category"])
    subcat["sales_rank"] = subcat["sales"].rank(ascending=False, method="first").astype(int)
    subcat["profit_rank"] = subcat["profit"].rank(ascending=False, method="first").astype(int)
    subcat["rank_gap_sales_minus_profit"] = subcat["sales_rank"] - subcat["profit_rank"]

    region = metrics.summarize(df, "region")
    high_disc = df["discount_pct"] > 20
    region_discount = (
        df.assign(sales_high_disc=df["sales"].where(high_disc, 0.0))
        .groupby("region")
        .agg(sales=("sales", "sum"), sales_high_disc=("sales_high_disc", "sum"))
        .reset_index()
    )
    region_discount["pct_sales_with_discount_over_20"] = metrics.safe_divide(
        region_discount["sales_high_disc"], region_discount["sales"]) * 100
    region = region.merge(region_discount[["region", "pct_sales_with_discount_over_20"]], on="region")

    dedup = df[~df["is_exact_duplicate"]]
    sens = pd.DataFrame([
        {"scenario": "all rows (used in this project)", **metrics.compute_kpis(df)},
        {"scenario": "excluding flagged exact duplicate rows", **metrics.compute_kpis(dedup)},
    ])

    tables = {
        "kpis_overall": pd.DataFrame([{**kpis, **{k: v for k, v in order_level.items() if k not in kpis}}]),
        "kpis_yearly": metrics.yearly_trend(df),
        "monthly_trend": metrics.monthly_trend(df),
        "category_performance": metrics.summarize(df, "category"),
        "subcategory_performance": subcat,
        "region_performance": region,
        "segment_performance": metrics.summarize(df, "segment"),
        "product_performance": products,
        "products_high_sales_weak_profit": metrics.high_sales_weak_profit(products),
        "top10_products_by_sales": products.head(10),
        "top10_products_by_profit": products.sort_values("profit", ascending=False).head(10),
        "bottom10_products_by_profit": products.sort_values("profit").head(10),
        "discount_band_summary": metrics.discount_band_summary(df),
        "discount_band_by_category": metrics.discount_band_by(df, "category"),
        "discount_band_by_region": metrics.discount_band_by(df, "region"),
        "discount_outlier_sensitivity": metrics.discount_outlier_sensitivity(df),
        "discount_correlation": metrics.discount_correlation(df),
        "sensitivity_excluding_duplicates": sens,
    }
    return {name: t.reset_index(drop=True) for name, t in tables.items()}
