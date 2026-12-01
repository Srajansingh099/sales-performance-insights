import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from src import analysis, config, database, validation


# ---------- SQL file parsing -------------------------------------------------
def test_parse_sql_file_splits_named_queries():
    text = "-- header\n-- name: one\nSELECT 1;\n\n-- name: two\nSELECT 2 AS x;\n"
    q = database.parse_sql_file(text)
    assert list(q) == ["one", "two"] and "SELECT 2" in q["two"]


def test_every_sql_file_has_named_queries():
    files = sorted(config.SQL_DIR.glob("*.sql"))
    assert len(files) >= 6
    for f in files:
        assert database.parse_sql_file(f.read_text(encoding="utf-8")), f"no '-- name:' queries in {f.name}"


# ---------- database build ---------------------------------------------------
def test_build_database_roundtrip(tmp_path, synthetic_clean):
    db = database.build_database(synthetic_clean, tmp_path / "t.db")
    with sqlite3.connect(db) as conn:
        n = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        d = conn.execute("SELECT order_date FROM orders LIMIT 1").fetchone()[0]
        s = conn.execute("SELECT SUM(sales) FROM orders").fetchone()[0]
    assert n == len(synthetic_clean) and len(d) == 10 and d[4] == "-"
    assert s == pytest.approx(synthetic_clean["sales"].sum())


def test_build_database_is_rebuildable(tmp_path, synthetic_clean):
    p = tmp_path / "t.db"
    database.build_database(synthetic_clean, p)
    database.build_database(synthetic_clean.head(10), p)  # replaces, does not append
    with sqlite3.connect(p) as conn:
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 10


def test_run_sql_scripts_missing_db(tmp_path):
    with pytest.raises(FileNotFoundError):
        database.run_sql_scripts(tmp_path / "none.db")


# ---------- comparison helpers (including negative tests) ------------------------
def test_values_close_semantics():
    assert validation.values_close(1.0, 1.0 + 1e-12)
    assert not validation.values_close(1.0, 1.001)
    assert validation.values_close(np.nan, None)          # both missing
    assert not validation.values_close(np.nan, 0.0)       # missing != zero
    assert validation.values_close("2014-01-03", "2014-01-03")
    assert not validation.values_close("a", "b")


def test_compare_tables_detects_value_mismatch():
    a = pd.DataFrame({"k": ["x", "y"], "v": [1.0, 2.0]})
    b = pd.DataFrame({"k": ["x", "y"], "v": [1.0, 2.5]})
    res = validation.compare_tables("t", a, b, "k", ["v"])
    failed = [r for r in res if not r["passed"]]
    assert len(failed) == 1 and failed[0]["key"] == "y" and failed[0]["abs_diff"] == pytest.approx(0.5)


def test_compare_tables_detects_missing_and_extra_keys():
    a = pd.DataFrame({"k": ["x", "y"], "v": [1.0, 2.0]})
    b = pd.DataFrame({"k": ["x", "z"], "v": [1.0, 3.0]})
    res = validation.compare_tables("t", a, b, "k", ["v"])
    failures = [r for r in res if not r["passed"]]
    assert {(r["key"], r["note"]) for r in failures} == {("y", "key only in left_only"), ("z", "key only in right_only")}
    assert next(r for r in res if r["metric"] == "row_count")["passed"]  # counts match; keys do not


def test_compare_tables_detects_row_count_difference():
    a = pd.DataFrame({"k": ["x", "y"], "v": [1.0, 2.0]})
    res = validation.compare_tables("t", a, a.head(1), "k", ["v"])
    assert any(r["metric"] == "row_count" and not r["passed"] for r in res)


# ---------- end-to-end SQL vs pandas on synthetic fixture --------------------------
@pytest.fixture()
def reconciled(tmp_path, synthetic_raw, synthetic_clean):
    tables = analysis.build_tables(synthetic_clean)
    db = database.build_database(synthetic_clean, tmp_path / "s.db")
    sql = database.run_sql_scripts(db)
    return synthetic_raw, synthetic_clean, tables, sql


def test_sql_and_pandas_agree_on_synthetic_fixture(reconciled):
    raw, clean, tables, sql = reconciled
    rep = validation.validate_all(raw, clean, tables, sql)
    failed = [c for c in rep["checks"] if not c["passed"]][:5]
    assert rep["summary"]["all_passed"], failed
    assert rep["summary"]["total_checks"] > 500


def test_validation_fails_when_sql_result_is_tampered(reconciled):
    raw, clean, tables, sql = reconciled
    key = ("02_category_subcategory", "category_performance")
    sql[key] = sql[key].copy()
    sql[key].loc[0, "sales"] += 1.0
    rep = validation.validate_all(raw, clean, tables, sql)
    assert not rep["summary"]["all_passed"]
    assert any(c["check"] == "category_performance" and c["metric"] == "sales" and not c["passed"] for c in rep["checks"])


def test_validation_fails_when_pandas_table_is_tampered(reconciled):
    raw, clean, tables, sql = reconciled
    tables["region_performance"] = tables["region_performance"].copy()
    tables["region_performance"].loc[0, "profit"] *= 1.01
    rep = validation.validate_all(raw, clean, tables, sql)
    assert any(c["check"] == "region_performance" and not c["passed"] for c in rep["checks"])


def test_validation_fails_when_cleaning_drops_a_row(reconciled):
    raw, clean, tables, sql = reconciled
    rep = validation.validate_all(raw, clean.iloc[1:], tables, sql)
    assert any(c["check"] == "raw_vs_clean" and c["metric"] == "row_count" and not c["passed"] for c in rep["checks"])


def test_report_is_machine_readable_json(tmp_path, reconciled):
    raw, clean, tables, sql = reconciled
    rep = validation.validate_all(raw, clean, tables, sql)
    path = validation.save_report(rep, tmp_path / "v.json")
    loaded = json.loads(path.read_text())
    assert loaded["summary"]["failed"] == 0 and loaded["tolerance"]["absolute"] == config.ABS_TOL
    c = loaded["checks"][0]
    assert {"check", "key", "metric", "pandas_value", "sql_value", "abs_diff", "passed"} <= set(c)
