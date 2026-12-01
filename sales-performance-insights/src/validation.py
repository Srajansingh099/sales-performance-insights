"""Independent reconciliation of pandas results against SQL results.

Every check records the compared values, the tolerance and a pass/fail flag, and
the whole report is exported as JSON so a failure can never be hidden.
"""
import json
import math
from pathlib import Path

import pandas as pd

from src import config, metrics


def _is_missing(x) -> bool:
    return x is None or (not isinstance(x, str) and pd.isna(x))


def values_close(a, b, rel_tol=config.REL_TOL, abs_tol=config.ABS_TOL) -> bool:
    """True when two values match: both missing, equal strings, or numbers within tolerance."""
    if _is_missing(a) or _is_missing(b):
        return _is_missing(a) and _is_missing(b)
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return math.isclose(float(a), float(b), rel_tol=rel_tol, abs_tol=abs_tol)


def _check(check, key, metric, left, right):
    ok = values_close(left, right)
    diff = None
    if not _is_missing(left) and not _is_missing(right) and not isinstance(left, str):
        diff = abs(float(left) - float(right))
    return {
        "check": check, "key": key, "metric": metric,
        "pandas_value": None if _is_missing(left) else (left if isinstance(left, str) else float(left)),
        "sql_value": None if _is_missing(right) else (right if isinstance(right, str) else float(right)),
        "abs_diff": diff, "abs_tolerance": config.ABS_TOL, "rel_tolerance": config.REL_TOL,
        "passed": bool(ok),
    }


def compare_scalars(check: str, pandas_vals: dict, sql_vals: dict, metrics_to_compare) -> list:
    return [_check(check, "overall", m, pandas_vals.get(m), sql_vals.get(m)) for m in metrics_to_compare]


def compare_tables(check: str, pandas_df: pd.DataFrame, sql_df: pd.DataFrame, keys, value_cols) -> list:
    """Compare two tables on key columns. Missing or extra keys are reported as failures."""
    keys = [keys] if isinstance(keys, str) else list(keys)
    results = []
    p = pandas_df.copy()
    s = sql_df.copy()
    for k in keys:
        p[k] = p[k].astype(str)
        s[k] = s[k].astype(str)
    results.append(_check(check, "all", "row_count", len(p), len(s)))
    merged = p[keys + value_cols].merge(s[keys + value_cols], on=keys, how="outer",
                                        suffixes=("__pd", "__sql"), indicator=True)
    for _, row in merged.iterrows():
        key = "|".join(str(row[k]) for k in keys)
        if row["_merge"] != "both":
            results.append({"check": check, "key": key, "metric": "key_present_in_both",
                            "pandas_value": None, "sql_value": None, "abs_diff": None,
                            "abs_tolerance": config.ABS_TOL, "rel_tolerance": config.REL_TOL,
                            "passed": False, "note": f"key only in {row['_merge']}"})
            continue
        for col in value_cols:
            results.append(_check(check, key, col, row[f"{col}__pd"], row[f"{col}__sql"]))
    return results


def raw_vs_clean_checks(raw: pd.DataFrame, clean: pd.DataFrame) -> list:
    """Totals computed straight from the raw file (no cleaning code) vs the cleaned data."""
    raw_vals = {
        "row_count": len(raw),
        "total_sales": float(raw["Sales"].sum()),
        "total_profit": float(raw["Profit"].sum()),
        "total_orders": int(raw["Order ID"].astype(str).str.strip().nunique()),
        "total_customers": int(raw["Customer ID"].astype(str).str.strip().nunique()),
        "units_sold": int(raw["Quantity"].sum()),
    }
    clean_vals = metrics.compute_kpis(clean)
    return compare_scalars("raw_vs_clean", {**raw_vals}, clean_vals, list(raw_vals))


def validate_all(raw, clean, tables: dict, sql_results: dict) -> dict:
    """Run every pandas-vs-SQL comparison and return the full report dict."""
    checks = []
    checks += raw_vs_clean_checks(raw, clean)

    sql = lambda stem, name: sql_results[(stem, name)]  # noqa: E731

    kpi_cols = ["row_count", "total_sales", "total_profit", "total_orders", "total_customers",
                "units_sold", "profit_margin_pct", "avg_order_value", "avg_order_profit",
                "period_start", "period_end"]
    kp = tables["kpis_overall"].iloc[0].to_dict()
    checks += compare_scalars("overall_kpis", kp, sql("01_kpis", "overall_kpis").iloc[0].to_dict(), kpi_cols)
    order_cols = ["total_orders", "avg_order_value", "avg_order_profit", "loss_making_orders", "loss_making_order_pct"]
    checks += compare_scalars("order_level_kpis", kp, sql("01_kpis", "order_level_kpis").iloc[0].to_dict(), order_cols)
    # AOV computed two different ways in SQL must also equal the pandas headline KPI.
    checks += compare_scalars("aov_two_sql_definitions",
                              sql("01_kpis", "overall_kpis").iloc[0].to_dict(),
                              sql("01_kpis", "order_level_kpis").iloc[0].to_dict(),
                              ["total_orders", "avg_order_value", "avg_order_profit"])

    group_cols = ["rows", "orders", "units", "sales", "profit", "loss_rows", "profit_margin_pct",
                  "loss_row_pct", "sales_share_pct", "profit_share_pct"]
    checks += compare_tables("category_performance", tables["category_performance"],
                             sql("02_category_subcategory", "category_performance"), "category", group_cols)
    checks += compare_tables("subcategory_performance", tables["subcategory_performance"],
                             sql("02_category_subcategory", "subcategory_performance"),
                             ["category", "sub_category"],
                             group_cols + ["sales_rank", "profit_rank", "rank_gap_sales_minus_profit"])
    checks += compare_tables("region_performance", tables["region_performance"],
                             sql("03_regional", "region_performance"), "region",
                             group_cols + ["pct_sales_with_discount_over_20"])

    rc = metrics.summarize(clean, ["region", "category"])[["region", "category", "sales", "profit", "profit_margin_pct"]]
    rc["pct_of_region_sales"] = rc["sales"] / rc.groupby("region")["sales"].transform("sum") * 100
    checks += compare_tables("region_category_margin", rc, sql("03_regional", "region_category_margin"),
                             ["region", "category"], ["sales", "profit", "profit_margin_pct", "pct_of_region_sales"])

    checks += compare_tables("monthly_trend", tables["monthly_trend"], sql("04_monthly_yearly", "monthly_trend"),
                             "year_month", ["orders", "sales", "profit", "profit_margin_pct",
                                            "sales_mom_pct", "cumulative_profit"])
    checks += compare_tables("yearly_trend", tables["kpis_yearly"], sql("04_monthly_yearly", "yearly_trend"),
                             "order_year", ["orders", "units", "sales", "profit", "profit_margin_pct",
                                            "sales_yoy_pct", "profit_yoy_pct"])

    checks += compare_tables("product_performance", tables["product_performance"],
                             sql("05_product_profitability", "product_performance"), "product_name",
                             ["rows", "orders", "sales", "profit", "profit_margin_pct"])
    hs = tables["products_high_sales_weak_profit"].assign(
        negative_profit=lambda d: d["negative_profit"].astype(int))
    checks += compare_tables("high_sales_weak_profit", hs,
                             sql("05_product_profitability", "high_sales_weak_profit"), "product_name",
                             ["sales", "profit", "profit_margin_pct", "sales_rank", "negative_profit"])
    checks += compare_tables("top10_products_by_profit", tables["top10_products_by_profit"],
                             sql("05_product_profitability", "top10_products_by_profit"), "product_name",
                             ["sales", "profit", "profit_margin_pct"])

    checks += compare_tables("discount_band_summary", tables["discount_band_summary"],
                             sql("06_discount_analysis", "discount_band_summary"), "discount_band", group_cols)
    disc_cols = ["rows", "sales", "profit", "profit_margin_pct", "loss_row_pct"]
    checks += compare_tables("discount_band_by_category", tables["discount_band_by_category"],
                             sql("06_discount_analysis", "discount_band_by_category"),
                             ["category", "discount_band"], disc_cols)
    checks += compare_tables("discount_band_by_region", tables["discount_band_by_region"],
                             sql("06_discount_analysis", "discount_band_by_region"),
                             ["region", "discount_band"], disc_cols)

    failed = [c for c in checks if not c["passed"]]
    by_check = {}
    for c in checks:
        agg = by_check.setdefault(c["check"], {"total": 0, "passed": 0})
        agg["total"] += 1
        agg["passed"] += int(c["passed"])
    return {
        "summary": {"total_checks": len(checks), "passed": len(checks) - len(failed),
                    "failed": len(failed), "all_passed": not failed},
        "tolerance": {"absolute": config.ABS_TOL, "relative": config.REL_TOL},
        "by_check": by_check,
        "checks": checks,
    }


def save_report(report: dict, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return path
