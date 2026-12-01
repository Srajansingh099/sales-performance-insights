import pandas as pd
import pytest

from src import config, loading


def test_validate_schema_accepts_complete_frame(synthetic_raw):
    loading.validate_schema(synthetic_raw)  # must not raise


def test_validate_schema_names_missing_columns(synthetic_raw):
    with pytest.raises(loading.SchemaError) as exc:
        loading.validate_schema(synthetic_raw.drop(columns=["Profit", "Order ID"]))
    assert "Profit" in str(exc.value) and "Order ID" in str(exc.value)


def test_missing_file_gives_actionable_error(tmp_path):
    with pytest.raises(FileNotFoundError) as exc:
        loading.load_raw_orders(tmp_path / "nope.xls")
    assert "data/raw/README.md" in str(exc.value)


def test_unsupported_extension(tmp_path):
    p = tmp_path / "data.json"
    p.write_text("{}")
    with pytest.raises(ValueError, match="Unsupported"):
        loading.load_raw_orders(p)


def test_csv_roundtrip_utf8(tmp_path, synthetic_raw):
    p = tmp_path / "orders.csv"
    synthetic_raw.to_csv(p, index=False)
    out = loading.load_raw_orders(p)
    assert len(out) == len(synthetic_raw)
    assert set(config.REQUIRED_COLUMNS) <= set(out.columns)


def test_csv_falls_back_to_cp1252(tmp_path, synthetic_raw):
    df = synthetic_raw.copy()
    df.loc[0, "Customer Name"] = "Jos\u00e9 Mu\u00f1oz"
    p = tmp_path / "orders_cp1252.csv"
    df.to_csv(p, index=False, encoding="cp1252")
    out = loading.load_raw_orders(p)
    assert out.loc[0, "Customer Name"] == "Jos\u00e9 Mu\u00f1oz"


def test_returns_ids_empty_for_csv(tmp_path, synthetic_raw):
    p = tmp_path / "orders.csv"
    synthetic_raw.to_csv(p, index=False)
    assert loading.load_returned_order_ids(p) == set()


def test_load_clean_csv_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        loading.load_clean_csv(tmp_path / "missing.csv")
