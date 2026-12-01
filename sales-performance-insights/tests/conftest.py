"""Shared fixtures.

SYNTHETIC DATA NOTICE: `synthetic_raw` / `synthetic_clean` are randomly generated
fixtures used ONLY to test code paths in isolation. No finding, KPI or chart in this
project is derived from them; all reported results come from the real Superstore file.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from src import cleaning, config  # noqa: E402

REAL_RAW = config.DEFAULT_RAW_FILE
needs_real_data = pytest.mark.skipif(not REAL_RAW.exists(), reason="raw Superstore file not present in data/raw/")


def make_synthetic_raw(n_orders=120, seed=7) -> pd.DataFrame:
    """Random raw-format orders (original column names), 24 consecutive months, mixed discounts."""
    rng = np.random.default_rng(seed)
    catalog = {
        "Furniture": ["Chairs", "Tables"], "Technology": ["Phones", "Copiers"],
        "Office Supplies": ["Paper", "Binders"],
    }
    products = []
    for cat, subs in catalog.items():
        for sub in subs:
            for j in range(5):
                products.append((cat, sub, f"{cat[:3].upper()}-{sub[:2].upper()}-{j:04d}", f"{sub} item {j}"))
    regions = ["East", "West", "Central", "South"]
    discounts = [0, 0, 0.1, 0.2, 0.2, 0.3, 0.5, 0.7]
    rows, row_id = [], 1
    for i in range(n_orders):
        month = i % 24
        order_date = pd.Timestamp(2014, 1, 1) + pd.DateOffset(months=month, days=int(rng.integers(0, 27)))
        cust = f"CU-{int(rng.integers(1, 40)):04d}"
        region = regions[int(rng.integers(0, 4))]
        for _ in range(int(rng.integers(1, 5))):
            cat, sub, pid, pname = products[int(rng.integers(0, len(products)))]
            disc = float(rng.choice(discounts))
            sales = float(round(rng.lognormal(4.5, 1.0), 2))
            profit = float(round(sales * (0.35 - 0.9 * disc + rng.normal(0, 0.05)), 4))
            rows.append({
                "Row ID": row_id, "Order ID": f"ORD-{i:05d}", "Order Date": order_date,
                "Ship Date": order_date + pd.Timedelta(days=3), "Ship Mode": "Standard Class",
                "Customer ID": cust, "Customer Name": f"Customer {cust}", "Segment": "Consumer",
                "Country": "United States", "City": "Springfield", "State": "State-" + region,
                "Postal Code": int(rng.choice([1040, 10001, 90210])), "Region": region,
                "Product ID": pid, "Category": cat, "Sub-Category": sub, "Product Name": pname,
                "Sales": sales, "Quantity": int(rng.integers(1, 8)), "Discount": disc, "Profit": profit,
            })
            row_id += 1
    return pd.DataFrame(rows)


@pytest.fixture()
def synthetic_raw():
    return make_synthetic_raw()


@pytest.fixture()
def synthetic_clean(synthetic_raw):
    clean, _ = cleaning.clean_orders(synthetic_raw)
    return clean


@pytest.fixture(scope="session")
def real_raw():
    if not REAL_RAW.exists():
        pytest.skip("raw Superstore file not present")
    from src import loading
    return loading.load_raw_orders(REAL_RAW)


@pytest.fixture(scope="session")
def real_clean(real_raw):
    clean, log = cleaning.clean_orders(real_raw)
    return clean
