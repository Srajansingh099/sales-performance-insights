import math

import numpy as np
import pandas as pd
import pytest

from src import cleaning, config, metrics


def _clean(rows):
    base = {
        "Row ID": 0, "Order ID": "A", "Order Date": pd.Timestamp("2016-01-10"),
        "Ship Date": pd.Timestamp("2016-01-12"), "Ship Mode": "Standard Class",
        "Customer ID": "C1", "Customer Name": "N", "Segment": "Consumer", "Country": "US",
        "City": "X", "State": "S", "Postal Code": 10001, "Region": "East", "Product ID": "P1",
        "Category": "Furniture", "Sub-Category": "Chairs", "Product Name": "P1", "Sales": 100.0,
        "Quantity": 1, "Discount": 0.0, "Profit": 10.0,
    }
    df = pd.DataFrame([{**base, **r, "Row ID": i + 1} for i, r in enumerate(rows)])
    return cleaning.clean_orders(df)[0]


def test_safe_divide_scalar_cases():
    assert metrics.safe_divide(10, 4) == 2.5
    assert math.isnan(metrics.safe_divide(10, 0))
    assert math.isnan(metrics.safe_divide(10, None))
    assert math.isnan(metrics.safe_divide(10, float("nan")))


def test_safe_divide_series_and_series_over_scalar():
    s = metrics.safe_divide(pd.Series([1.0, 2.0, 3.0]), pd.Series([2.0, 0.0, 6.0]))
    assert s.iloc[0] == 0.5 and np.isnan(s.iloc[1]) and s.iloc[2] == 0.5
    z = metrics.safe_divide(pd.Series([1.0, 2.0]), 0)
    assert z.isna().all()
    assert list(metrics.safe_divide(pd.Series([2.0, 4.0]), 2)) == [1.0, 2.0]


def test_kpis_known_values_distinct_orders_not_rows():
    df = _clean([
        {"Order ID": "A", "Customer ID": "C1", "Sales": 100, "Profit": 20, "Quantity": 2},
        {"Order ID": "A", "Customer ID": "C1", "Sales": 50, "Profit": -10, "Quantity": 1},
        {"Order ID": "B", "Customer ID": "C2", "Sales": 150, "Profit": 40, "Quantity": 3},
    ])
    k = metrics.compute_kpis(df)
    assert k["row_count"] == 3 and k["total_orders"] == 2 and k["total_customers"] == 2
    assert k["total_sales"] == 300 and k["total_profit"] == 50 and k["units_sold"] == 6
    assert k["profit_margin_pct"] == pytest.approx(50 / 300 * 100)
    assert k["avg_order_value"] == 150 and k["avg_order_profit"] == 25


def test_aggregate_margin_is_not_mean_of_row_margins():
    df = _clean([{"Sales": 1000, "Profit": 100}, {"Sales": 10, "Profit": 9}])
    aggregate = metrics.compute_kpis(df)["profit_margin_pct"]
    mean_of_rows = (df["profit"] / df["sales"]).mean() * 100
    assert aggregate == pytest.approx(109 / 1010 * 100)
    assert abs(aggregate - mean_of_rows) > 20


def test_kpis_on_empty_frame_do_not_crash():
    df = _clean([{}]).iloc[0:0]
    k = metrics.compute_kpis(df)
    assert k["total_orders"] == 0 and k["total_sales"] == 0
    assert math.isnan(k["profit_margin_pct"]) and math.isnan(k["avg_order_value"])
    assert k["period_start"] is None


def test_zero_sales_group_gives_nan_margin_not_error():
    df = _clean([{"Order ID": "A", "Sales": 0.0, "Profit": 0.0}])
    g = metrics.summarize(df, "region")
    assert np.isnan(g.loc[0, "profit_margin_pct"])


def test_order_level_summary_counts_loss_making_orders():
    df = _clean([
        {"Order ID": "A", "Sales": 100, "Profit": 30}, {"Order ID": "A", "Sales": 100, "Profit": -50},
        {"Order ID": "B", "Sales": 100, "Profit": 10},
    ])
    o = metrics.order_level_summary(df)
    assert o["total_orders"] == 2 and o["loss_making_orders"] == 1
    assert o["avg_order_value"] == 150 and o["avg_order_profit"] == pytest.approx(-5)


def test_grouped_totals_reconcile_to_overall(synthetic_clean):
    total_sales, total_profit = synthetic_clean["sales"].sum(), synthetic_clean["profit"].sum()
    for by in ("category", "region", "segment", "year_month", ["category", "sub_category"], "discount_band"):
        g = metrics.summarize(synthetic_clean, by)
        assert g["sales"].sum() == pytest.approx(total_sales)
        assert g["profit"].sum() == pytest.approx(total_profit)
        assert g["rows"].sum() == len(synthetic_clean)
        assert g["sales_share_pct"].sum() == pytest.approx(100)


def test_group_orders_may_exceed_total_because_orders_span_groups():
    df = _clean([{"Order ID": "A", "Category": "Furniture"}, {"Order ID": "A", "Category": "Technology"}])
    assert metrics.summarize(df, "category")["orders"].sum() == 2
    assert metrics.compute_kpis(df)["total_orders"] == 1


def test_monthly_trend_fills_gap_months_with_zero_and_nan_margin():
    df = _clean([
        {"Order ID": "A", "Order Date": pd.Timestamp("2016-01-05"), "Ship Date": pd.Timestamp("2016-01-06"), "Sales": 100, "Profit": 10},
        {"Order ID": "B", "Order Date": pd.Timestamp("2016-03-05"), "Ship Date": pd.Timestamp("2016-03-06"), "Sales": 200, "Profit": 20},
    ])
    m = metrics.monthly_trend(df)
    assert list(m["year_month"]) == ["2016-01", "2016-02", "2016-03"]
    feb = m[m["year_month"] == "2016-02"].iloc[0]
    assert feb["sales"] == 0 and feb["orders"] == 0 and np.isnan(feb["profit_margin_pct"])
    assert m["cumulative_profit"].iloc[-1] == 30


def test_yearly_growth_first_year_is_nan():
    df = _clean([
        {"Order ID": "A", "Order Date": pd.Timestamp("2015-02-01"), "Ship Date": pd.Timestamp("2015-02-02"), "Sales": 100},
        {"Order ID": "B", "Order Date": pd.Timestamp("2016-02-01"), "Ship Date": pd.Timestamp("2016-02-02"), "Sales": 150},
    ])
    y = metrics.yearly_trend(df)
    assert np.isnan(y.loc[0, "sales_yoy_pct"]) and y.loc[1, "sales_yoy_pct"] == pytest.approx(50)


def test_high_sales_weak_profit_rule():
    # 10 products -> top 1/10 = 1 product by sales. It qualifies only if margin < 5%.
    rows = [{"Order ID": f"O{i}", "Product Name": f"Prod{i}", "Product ID": f"P{i}", "Sales": 1000 - i * 10, "Profit": 1.0}
            for i in range(10)]
    weak = metrics.high_sales_weak_profit(metrics.product_summary(_clean(rows)))
    assert list(weak["product_name"]) == ["Prod0"] and bool(weak["negative_profit"].iloc[0]) is False
    rows[0]["Profit"] = 500.0  # healthy margin -> not flagged
    assert metrics.high_sales_weak_profit(metrics.product_summary(_clean(rows))).empty


def test_discount_band_summary_order_and_sample_sizes(synthetic_clean):
    b = metrics.discount_band_summary(synthetic_clean)
    order = [x for x in config.DISCOUNT_BAND_ORDER if x in set(b["discount_band"])]
    assert list(b["discount_band"]) == order
    assert b["rows"].sum() == len(synthetic_clean)


def test_discount_outlier_sensitivity_removes_worst_rows():
    rows = [{"Order ID": f"O{i}", "Discount": 0.7, "Sales": 100, "Profit": -10.0} for i in range(12)]
    rows[0]["Profit"] = -1000.0
    s = metrics.discount_outlier_sensitivity(_clean(rows), n_rows=1)
    r = s.iloc[0]
    assert r["rows_all"] == 12 and r["rows_excl_top_losses"] == 11
    assert r["profit_all"] == pytest.approx(-1110) and r["profit_excl_top_losses"] == pytest.approx(-110)


def test_spearman_known_values_and_ties():
    x = pd.Series([1, 2, 3, 4])
    assert metrics.spearman(x, pd.Series([1, 3, 2, 4])) == pytest.approx(0.8)   # hand-computed
    assert metrics.spearman(x, pd.Series([4, 3, 2, 1])) == pytest.approx(-1.0)
    # with ties: average ranks must be used (matches scipy when available)
    a, b = pd.Series([1, 1, 2, 3, 3]), pd.Series([2, 1, 1, 4, 3])
    scipy_stats = pytest.importorskip("scipy.stats")
    assert metrics.spearman(a, b) == pytest.approx(scipy_stats.spearmanr(a, b)[0])


def test_discount_correlation_needs_no_scipy(synthetic_clean, monkeypatch):
    import builtins
    real_import = builtins.__import__
    def no_scipy(name, *a, **k):
        if name.startswith("scipy"):
            raise ModuleNotFoundError("scipy blocked for this test")
        return real_import(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_scipy)
    out = metrics.discount_correlation(synthetic_clean)
    assert out["spearman_rho"].between(-1, 1).all() and out["spearman_rho"].iloc[0] < 0
