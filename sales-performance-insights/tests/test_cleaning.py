import numpy as np
import pandas as pd
import pytest

from src import cleaning, config, metrics


def _row(**over):
    base = {
        "Row ID": 1, "Order ID": "A-1", "Order Date": pd.Timestamp("2016-03-05"),
        "Ship Date": pd.Timestamp("2016-03-08"), "Ship Mode": "Second Class",
        "Customer ID": "C-1", "Customer Name": "Ann", "Segment": "Consumer",
        "Country": "United States", "City": "Boston", "State": "Massachusetts",
        "Postal Code": 2108, "Region": "East", "Product ID": "P-1", "Category": "Furniture",
        "Sub-Category": "Chairs", "Product Name": "Chair A", "Sales": 100.0,
        "Quantity": 2, "Discount": 0.2, "Profit": 10.0,
    }
    base.update(over)
    return base


def _frame(*rows):
    return pd.DataFrame([{**r, "Row ID": i + 1} for i, r in enumerate(rows)])


def test_row_count_preserved_and_input_not_mutated(synthetic_raw):
    before = synthetic_raw.copy(deep=True)
    clean, _ = cleaning.clean_orders(synthetic_raw)
    assert len(clean) == len(synthetic_raw)
    pd.testing.assert_frame_equal(synthetic_raw, before)


def test_column_rename_and_types():
    clean, _ = cleaning.clean_orders(_frame(_row()))
    assert "sub_category" in clean.columns and "Sub-Category" not in clean.columns
    assert pd.api.types.is_datetime64_any_dtype(clean["order_date"])
    assert pd.api.types.is_float_dtype(clean["sales"])
    assert pd.api.types.is_integer_dtype(clean["quantity"])
    assert clean.loc[0, "year_month"] == "2016-03"
    assert clean.loc[0, "ship_days"] == 3


def test_string_dates_are_parsed():
    r = _row(**{"Order Date": "3/5/2016", "Ship Date": "3/8/2016"})
    clean, _ = cleaning.clean_orders(_frame(r))
    assert clean.loc[0, "order_date"] == pd.Timestamp("2016-03-05")


def test_bad_date_string_raises():
    with pytest.raises(cleaning.DataQualityError, match="Order Date"):
        cleaning.clean_orders(_frame(_row(**{"Order Date": "not a date"})))


def test_postal_code_leading_zero_restored_and_logged():
    clean, log = cleaning.clean_orders(_frame(_row(**{"Postal Code": 2108}), _row(**{"Postal Code": 90210})))
    assert list(clean["postal_code"]) == ["02108", "90210"]
    assert any("Postal Code" in e["issue"] and e["rows_affected"] == 1 for e in log)


def test_whitespace_trimmed_and_logged():
    clean, log = cleaning.clean_orders(_frame(_row(**{"Product Name": "  Chair A "}), _row(**{"Product Name": "Chair A"})))
    assert clean["product_name"].nunique() == 1
    assert any("Product Name" in e["issue"] for e in log)


def test_exact_duplicate_is_flagged_not_dropped():
    r = _row()
    clean, log = cleaning.clean_orders(_frame(r, r))
    assert len(clean) == 2
    assert list(clean["is_exact_duplicate"]) == [False, True]
    entry = next(e for e in log if "duplicate" in e["issue"].lower())
    assert entry["rows_affected"] == 1 and "KEPT" in entry["decision"]


def test_same_order_product_different_quantity_is_not_a_duplicate():
    clean, _ = cleaning.clean_orders(_frame(_row(Quantity=2), _row(Quantity=4)))
    assert not clean["is_exact_duplicate"].any()


@pytest.mark.parametrize("col", ["Sales", "Profit", "Order ID", "Order Date"])
def test_missing_required_value_raises(col):
    df = _frame(_row(), _row())
    df[col] = df[col].astype(object)
    df.loc[1, col] = None
    with pytest.raises(cleaning.DataQualityError, match=col):
        cleaning.clean_orders(df)


def test_non_numeric_sales_raises():
    with pytest.raises(cleaning.DataQualityError, match="Sales"):
        cleaning.clean_orders(_frame(_row(Sales="abc")))


@pytest.mark.parametrize("over,match", [
    ({"Discount": 1.5}, "Discount"), ({"Discount": -0.1}, "Discount"),
    ({"Quantity": 0}, "Quantity"), ({"Sales": -5.0}, "Sales"),
])
def test_impossible_values_raise(over, match):
    with pytest.raises(cleaning.DataQualityError, match=match):
        cleaning.clean_orders(_frame(_row(**over)))


def test_duplicate_row_id_raises():
    df = pd.DataFrame([_row(), _row()])  # both Row ID 1
    with pytest.raises(cleaning.DataQualityError, match="Row ID"):
        cleaning.clean_orders(df)


def test_negative_profit_rows_are_kept_and_flagged():
    clean, log = cleaning.clean_orders(_frame(_row(Profit=-50.0), _row(Profit=5.0)))
    assert list(clean["is_loss_row"]) == [True, False]
    assert next(e for e in log if "Negative-profit" in e["issue"])["rows_affected"] == 1


def test_order_consistency_violation_is_reported():
    clean, log = cleaning.clean_orders(_frame(_row(), _row(**{"Customer ID": "C-2"})))
    assert any("conflicting" in e["issue"] for e in log)


def test_returns_are_logged_when_provided():
    _, log = cleaning.clean_orders(_frame(_row()), returned_order_ids={"A-1"})
    assert any("Returns sheet" in e["issue"] and e["rows_affected"] == 1 for e in log)


@pytest.mark.parametrize("pct,band", [
    (0, "0%"), (10, "1-19%"), (15, "1-19%"), (19, "1-19%"), (20, "20%"), (21, "21-40%"),
    (32, "21-40%"), (40, "21-40%"), (41, "41-60%"), (60, "41-60%"), (61, "61-80%"),
    (80, "61-80%"), (81, "81-100%"), (100, "81-100%"),
])
def test_discount_band_boundaries(pct, band):
    assert str(metrics.assign_discount_band(pd.Series([pct]))[0]) == band


def test_discount_pct_derivation_handles_float_noise():
    clean, _ = cleaning.clean_orders(_frame(_row(Discount=0.32), _row(Discount=0.15), _row(Discount=0.7)))
    assert list(clean["discount_pct"]) == [32, 15, 70]
    assert list(clean["discount_band"]) == ["21-40%", "1-19%", "61-80%"]
