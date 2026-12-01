"""End-to-end tests on the REAL dataset. Skipped when data/raw/Superstore.xls is absent."""
import json

import matplotlib.pyplot as plt
import pandas as pd
import pytest

import run_analysis
from src import analysis, cleaning, config, loading
from tests.conftest import REAL_RAW, needs_real_data

pytestmark = needs_real_data

# Golden values for the 2014-2017, 9,994-row Superstore edition (SHA-256 in data/raw/README.md).
GOLDEN = {"rows": 9994, "sales": 2297200.8603, "profit": 286397.0217, "orders": 5009, "customers": 793, "units": 37873}


def test_real_data_golden_kpis(real_clean):
    from src import metrics
    k = metrics.compute_kpis(real_clean)
    assert k["row_count"] == GOLDEN["rows"]
    assert k["total_sales"] == pytest.approx(GOLDEN["sales"], abs=1e-3)
    assert k["total_profit"] == pytest.approx(GOLDEN["profit"], abs=1e-3)
    assert k["total_orders"] == GOLDEN["orders"] and k["total_customers"] == GOLDEN["customers"]
    assert k["units_sold"] == GOLDEN["units"]
    assert k["profit_margin_pct"] == pytest.approx(286397.0217 / 2297200.8603 * 100)
    assert (k["period_start"], k["period_end"]) == ("2014-01-03", "2017-12-30")


def test_cleaning_is_lossless_on_real_data(real_raw, real_clean):
    assert len(real_clean) == len(real_raw)
    assert real_clean["sales"].sum() == pytest.approx(real_raw["Sales"].sum())
    assert real_clean["is_exact_duplicate"].sum() == 1
    assert (real_clean["postal_code"].str.len() == 5).all()
    assert real_clean["product_name"].str.strip().eq(real_clean["product_name"]).all()


def test_real_grouped_totals_reconcile(real_clean):
    t = analysis.build_tables(real_clean)
    total_sales, total_profit = real_clean["sales"].sum(), real_clean["profit"].sum()
    for name in ("category_performance", "subcategory_performance", "region_performance", "segment_performance",
                 "discount_band_summary", "monthly_trend"):
        assert t[name]["sales"].sum() == pytest.approx(total_sales), name
        assert t[name]["profit"].sum() == pytest.approx(total_profit), name
    assert t["kpis_yearly"]["sales"].sum() == pytest.approx(total_sales)
    assert len(t["monthly_trend"]) == 48


def test_full_pipeline_writes_all_outputs_and_passes_validation(tmp_path, monkeypatch):
    out = tmp_path / "outputs"
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(config, "CLEAN_CSV", tmp_path / "processed" / "clean.csv")
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "processed" / "s.db")
    monkeypatch.setattr(config, "CHARTS_DIR", out / "charts")
    monkeypatch.setattr(config, "TABLES_DIR", out / "tables")
    monkeypatch.setattr(config, "REPORTS_DIR", out / "reports")
    assert run_analysis.main(["--raw", str(REAL_RAW)]) == 0

    val = json.loads((out / "reports" / "validation_report.json").read_text())
    assert val["summary"]["all_passed"] and val["summary"]["failed"] == 0
    assert val["summary"]["total_checks"] > 10000
    for name in ("findings_report.md", "data_quality_report.md"):
        assert (out / "reports" / name).stat().st_size > 500
    pngs = sorted((out / "charts").glob("*.png"))
    assert len(pngs) >= 5
    for p in pngs:
        assert plt.imread(p).shape[1] >= 2000, p.name
    kpis = pd.read_csv(out / "tables" / "kpis_overall.csv").iloc[0]
    assert kpis["total_orders"] == GOLDEN["orders"]
    # re-running into the same folders must work (idempotent)
    assert run_analysis.main(["--raw", str(REAL_RAW), "--skip-charts"]) == 0


def test_pipeline_reports_missing_input_clearly(capsys):
    with pytest.raises(FileNotFoundError, match="data/raw/README.md"):
        run_analysis.main(["--raw", "does/not/exist.xls"])


def test_pipeline_rejects_file_with_missing_column(tmp_path, real_raw):
    bad = real_raw.drop(columns=["Profit"])
    p = tmp_path / "bad.csv"
    bad.to_csv(p, index=False)
    with pytest.raises(loading.SchemaError, match="Profit"):
        run_analysis.main(["--raw", str(p)])


def test_cleaning_rejects_corrupted_real_data(real_raw):
    corrupted = real_raw.copy()
    corrupted.loc[5, "Sales"] = None
    with pytest.raises(cleaning.DataQualityError, match="Sales"):
        cleaning.clean_orders(corrupted)


def test_sql_scripts_run_against_real_db(tmp_path, real_clean):
    from src import database
    db = database.build_database(real_clean, tmp_path / "r.db")
    res = database.run_sql_scripts(db)
    assert len(res) == 14
    kpi = res[("01_kpis", "overall_kpis")].iloc[0]
    assert kpi["total_orders"] == GOLDEN["orders"] and kpi["total_customers"] == GOLDEN["customers"]
    assert kpi["total_sales"] == pytest.approx(GOLDEN["sales"], abs=1e-3)
