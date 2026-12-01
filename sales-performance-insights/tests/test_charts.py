"""Chart fidelity: values drawn on the axes must equal the analysis table values."""
import matplotlib.pyplot as plt
import numpy as np
import pytest

from src import analysis, visualization as viz


@pytest.fixture()
def tables(synthetic_clean):
    return analysis.build_tables(synthetic_clean)


def _bars(ax):
    return [p for p in ax.patches]


def test_monthly_chart_bars_match_profit(tables):
    m = tables["monthly_trend"]
    fig = viz.plot_monthly_trend(m)
    ax_sales, ax_profit = fig.axes[0], fig.axes[1]
    heights = [p.get_height() for p in _bars(ax_profit)]
    assert np.allclose(heights, m["profit"].to_numpy())
    line = ax_sales.lines[0]
    assert np.allclose(line.get_ydata(), m["sales"].to_numpy())
    plt.close(fig)


def test_subcategory_chart_sorted_and_values_match(tables):
    sub = tables["subcategory_performance"]
    fig = viz.plot_subcategory_profit(sub)
    ax = fig.axes[0]
    widths = [p.get_width() for p in _bars(ax)]
    labels = [t.get_text() for t in ax.get_yticklabels()]
    expected = sub.sort_values("profit")
    assert labels == list(expected["sub_category"])
    assert np.allclose(widths, expected["profit"].to_numpy())
    plt.close(fig)


def test_subcategory_chart_colours_losses_differently(tables):
    sub = tables["subcategory_performance"].copy()
    sub.loc[sub.index[0], "profit"] = -abs(sub.loc[sub.index[0], "profit"]) - 1
    fig = viz.plot_subcategory_profit(sub)
    colors = {tuple(np.round(p.get_facecolor(), 3)) for p in _bars(fig.axes[0])}
    assert len(colors) == 2
    plt.close(fig)


def test_region_chart_values_match(tables):
    reg = tables["region_performance"].sort_values("sales", ascending=False)
    fig = viz.plot_region_comparison(tables["region_performance"])
    ax = fig.axes[0]
    h = [p.get_height() for p in _bars(ax)]
    assert np.allclose(h[:len(reg)], reg["sales"].to_numpy())
    assert np.allclose(h[len(reg):], reg["profit"].to_numpy())
    plt.close(fig)


def test_discount_chart_values_and_order_match(tables):
    b = tables["discount_band_summary"]
    fig = viz.plot_discount_profitability(b)
    left, right = fig.axes[0], fig.axes[1]
    assert np.allclose([p.get_height() for p in _bars(left)], b["profit_margin_pct"].to_numpy())
    assert np.allclose([p.get_height() for p in _bars(right)], b["loss_row_pct"].to_numpy())
    assert [t.get_text().split("\n")[0] for t in left.get_xticklabels()] == list(b["discount_band"])
    plt.close(fig)


def test_scatter_points_match(tables):
    sub = tables["subcategory_performance"]
    fig = viz.plot_sales_vs_profit_subcategory(sub)
    off = fig.axes[0].collections[0].get_offsets()
    assert np.allclose(off[:, 0], sub["sales"].to_numpy()) and np.allclose(off[:, 1], sub["profit"].to_numpy())
    plt.close(fig)


def test_save_path_writes_high_resolution_png(tmp_path, tables):
    out = tmp_path / "sub" / "m.png"
    viz.plot_monthly_trend(tables["monthly_trend"], out)
    assert out.exists()
    img = plt.imread(out)
    assert img.shape[1] >= 2000 and img.shape[0] >= 1200


def test_label_formatter_does_not_round_small_values_away():
    assert viz._k(949.5) == "0.9K" and viz._k(-1189.1) == "-1.2K"
    assert viz._k(55618) == "56K" and viz._k(1_250_000) == "1.25M"
