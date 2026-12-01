"""Charts. Every function takes an analysis table, draws from exactly those values,
and returns the Figure (saved as a high-resolution PNG when `save_path` is given)."""
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

# Okabe-Ito colour-blind-safe palette
BLUE, GREEN, RED, ORANGE, GREY = "#0072B2", "#009E73", "#D55E00", "#E69F00", "#6B6B6B"
DPI = 200
FOOTER = ("Source: Tableau Sample Superstore (GitHub mirror), orders 2014-01-03 to 2017-12-30. "
          "Currency not documented; amounts are plain numbers.")

plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 15, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "figure.facecolor": "white",
})


def _kt(v, _pos=None):
    """Axis tick formatter: 1,250,000 -> 1.25M ; 45,000 -> 45K."""
    if abs(v) >= 1e6:
        return f"{v / 1e6:,.2f}M".replace(".00M", "M")
    return f"{v / 1e3:,.0f}K"


def _k(v, _pos=None):
    """Data-label formatter: like _kt, but one decimal below 10K so small values are not rounded away."""
    if abs(v) >= 1e6:
        return f"{v / 1e6:,.2f}M"
    if abs(v) >= 1e4:
        return f"{v / 1e3:,.0f}K"
    return f"{v / 1e3:,.1f}K"


def _finish(fig, save_path, footer=True):
    if footer:
        fig.text(0.01, 0.005, FOOTER, fontsize=8, color=GREY, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.025, 1, 1))
    if save_path is not None:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=DPI, facecolor="white")
        plt.close(fig)
    return fig


def plot_monthly_trend(monthly: pd.DataFrame, save_path=None):
    """Monthly sales (line) and profit (bars; losses in red)."""
    m = monthly.reset_index(drop=True)
    x = np.arange(len(m))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 8), sharex=True, gridspec_kw={"height_ratios": [1.2, 1]})
    ax1.plot(x, m["sales"], color=BLUE, marker="o", markersize=4, linewidth=2, label="Sales")
    ax1.set_ylabel("Monthly sales")
    ax1.set_ylim(0, m["sales"].max() * 1.12)
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(_kt))
    peak = int(m["sales"].idxmax())
    ax1.annotate(f"Peak: {m.loc[peak, 'year_month']}\n{_k(m.loc[peak, 'sales'])}",
                 (peak, m.loc[peak, "sales"]), xytext=(-70, -5), textcoords="offset points",
                 arrowprops={"arrowstyle": "->", "color": GREY}, fontsize=10)
    ax1.set_title("Monthly sales and profit, 2014-2017")
    colors = np.where(m["profit"] >= 0, GREEN, RED)
    ax2.bar(x, m["profit"], color=colors, width=0.75)
    ax2.axhline(0, color="black", linewidth=0.8)
    ax2.set_ylabel("Monthly profit")
    ax2.yaxis.set_major_formatter(mtick.FuncFormatter(_kt))
    ax2.legend(handles=[Patch(color=GREEN, label="Profit"), Patch(color=RED, label="Loss month")],
               loc="upper left", frameon=False)
    ticks = [i for i, ym in enumerate(m["year_month"]) if ym.endswith(("-01", "-04", "-07", "-10"))]
    ax2.set_xticks(ticks)
    ax2.set_xticklabels([m.loc[i, "year_month"] for i in ticks], rotation=45, ha="right")
    for i, ym in enumerate(m["year_month"]):
        if ym.endswith("-01") and i:
            ax1.axvline(i - 0.5, color=GREY, linewidth=0.6, linestyle=":")
            ax2.axvline(i - 0.5, color=GREY, linewidth=0.6, linestyle=":")
    return _finish(fig, save_path)


def plot_subcategory_profit(sub: pd.DataFrame, save_path=None):
    """Profit by sub-category, sorted, with losses highlighted and margin labelled."""
    s = sub.sort_values("profit", ascending=True).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(12, 8))
    colors = np.where(s["profit"] >= 0, GREEN, RED)
    ax.barh(s["sub_category"], s["profit"], color=colors)
    ax.axvline(0, color="black", linewidth=0.8)
    span = s["profit"].abs().max()
    for i, row in s.iterrows():
        pad = span * 0.012
        ha = "left" if row["profit"] >= 0 else "right"
        xpos = row["profit"] + (pad if row["profit"] >= 0 else -pad)
        ax.text(xpos, i, f"{_k(row['profit'])}  ({row['profit_margin_pct']:.1f}% margin)",
                va="center", ha=ha, fontsize=9.5)
    ax.set_xlim(s["profit"].min() - span * 0.35, s["profit"].max() + span * 0.35)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(_kt))
    ax.set_xlabel("Total profit")
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Patch(color=GREEN, label="Profitable"), Patch(color=RED, label="Loss-making")],
              loc="lower right", frameon=False)
    ax.set_title("Profit by sub-category (losses in red)")
    return _finish(fig, save_path)


def plot_region_comparison(region: pd.DataFrame, save_path=None):
    """Sales and profit side by side per region, with profit margin annotated."""
    r = region.sort_values("sales", ascending=False).reset_index(drop=True)
    x = np.arange(len(r))
    w = 0.38
    fig, ax = plt.subplots(figsize=(11, 7))
    b1 = ax.bar(x - w / 2, r["sales"], w, color=BLUE, label="Sales")
    b2 = ax.bar(x + w / 2, r["profit"], w, color=GREEN, label="Profit")
    for rect, v in zip(b1, r["sales"]):
        ax.text(rect.get_x() + rect.get_width() / 2, v, _k(v), ha="center", va="bottom", fontsize=10)
    for rect, v, mg in zip(b2, r["profit"], r["profit_margin_pct"]):
        ax.text(rect.get_x() + rect.get_width() / 2, v, f"{_k(v)}\n{mg:.1f}% margin",
                ha="center", va="bottom", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(r["region"])
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_kt))
    ax.set_ylabel("Total amount")
    ax.set_ylim(0, r["sales"].max() * 1.12)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False)
    ax.set_title("Sales and profit by region")
    return _finish(fig, save_path)


def plot_discount_profitability(bands: pd.DataFrame, save_path=None):
    """Aggregate profit margin and loss-row share per discount band, with sample sizes."""
    b = bands.reset_index(drop=True)
    x = np.arange(len(b))
    labels = [f"{band}\n(n={n:,})" for band, n in zip(b["discount_band"], b["rows"])]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 7))
    colors = np.where(b["profit_margin_pct"] >= 0, GREEN, RED)
    ax1.bar(x, b["profit_margin_pct"], color=colors)
    ax1.axhline(0, color="black", linewidth=0.8)
    for i, v in enumerate(b["profit_margin_pct"]):
        ax1.text(i, v + (3 if v >= 0 else -3), f"{v:.1f}%", ha="center", va="bottom" if v >= 0 else "top", fontsize=10)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5)
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax1.set_ylabel("Aggregate profit margin (sum profit / sum sales)")
    lo, hi = b["profit_margin_pct"].min(), b["profit_margin_pct"].max()
    ax1.set_ylim(lo - 0.18 * (hi - lo), hi + 0.15 * (hi - lo))
    ax1.set_title("Profit margin by discount band", fontsize=13)
    ax1.set_xlabel("Discount band (n = order lines)")
    ax2.bar(x, b["loss_row_pct"], color=ORANGE)
    for i, v in enumerate(b["loss_row_pct"]):
        ax2.text(i, v + 1.5, f"{v:.0f}%", ha="center", va="bottom", fontsize=10)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9.5)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_ylim(0, 115)
    ax2.set_ylabel("Share of order lines with negative profit")
    ax2.set_title("Loss-making lines by discount band", fontsize=13)
    ax2.set_xlabel("Discount band (n = order lines)")
    fig.suptitle("Discount level vs profitability (association, not proof of cause)", fontsize=15, fontweight="bold")
    return _finish(fig, save_path)


# Label offsets (dx, dy in points, horizontal alignment) for points that would otherwise overlap.
_LABEL_OFFSETS = {
    "Envelopes": (-8, 10, "right"),
    "Labels": (-10, -3, "right"),
    "Art": (9, -14, "left"),
    "Fasteners": (9, -14, "left"),
}


def plot_sales_vs_profit_subcategory(sub: pd.DataFrame, save_path=None):
    """Sales leaders vs profit leaders: sub-category sales against profit."""
    s = sub.reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(12, 8))
    colors = np.where(s["profit"] >= 0, BLUE, RED)
    ax.scatter(s["sales"], s["profit"], s=90, c=colors, zorder=3)
    ax.axhline(0, color="black", linewidth=0.8)
    for _, row in s.iterrows():
        dx, dy, ha = _LABEL_OFFSETS.get(row["sub_category"], (7, 6, "left"))
        ax.annotate(row["sub_category"], (row["sales"], row["profit"]), xytext=(dx, dy),
                    textcoords="offset points", fontsize=9.5, ha=ha)
    ax.margins(x=0.08, y=0.06)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(_kt))
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(_kt))
    ax.set_xlabel("Total sales")
    ax.set_ylabel("Total profit")
    ax.legend(handles=[Patch(color=BLUE, label="Profitable"), Patch(color=RED, label="Loss-making")],
              loc="upper left", frameon=False)
    ax.set_title("Sales vs profit by sub-category: sales leaders are not always profit leaders")
    return _finish(fig, save_path)
