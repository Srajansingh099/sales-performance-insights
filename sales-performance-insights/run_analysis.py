#!/usr/bin/env python
"""Run the full pipeline: load -> validate -> clean -> save -> SQLite -> analyse ->
reconcile pandas vs SQL -> charts -> reports.

Usage:  python run_analysis.py [--raw path/to/Superstore.xls] [--skip-charts]
Exit code 0 only if every step succeeded and every SQL/pandas check passed.
"""
import argparse
import logging
import os
import sys

os.environ.setdefault("MPLBACKEND", "Agg")  # headless-safe; set before matplotlib is imported

from src import analysis, cleaning, config, database, loading, report, validation  # noqa: E402

log = logging.getLogger("pipeline")


def _rel(path) -> str:
    """Show a path relative to the project when possible (output dirs may live elsewhere, e.g. in tests)."""
    try:
        return str(path.relative_to(config.PROJECT_ROOT))
    except ValueError:
        return str(path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", default=None, help="Path to Superstore .xls/.xlsx/.csv (default: data/raw/Superstore.xls)")
    parser.add_argument("--skip-charts", action="store_true", help="Skip PNG chart generation")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    for d in (config.PROCESSED_DIR, config.CHARTS_DIR, config.TABLES_DIR, config.REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    log.info("1/7 Loading raw data")
    raw = loading.load_raw_orders(args.raw)
    returned = loading.load_returned_order_ids(args.raw)
    log.info("    %s rows x %s columns", f"{len(raw):,}", raw.shape[1])

    log.info("2/7 Cleaning and validating")
    clean, dq_log = cleaning.clean_orders(raw, returned)
    clean.to_csv(config.CLEAN_CSV, index=False)
    (config.REPORTS_DIR / "data_quality_report.md").write_text(report.build_data_quality_report(dq_log, clean), encoding="utf-8")
    import pandas as pd
    pd.DataFrame(dq_log).to_csv(config.TABLES_DIR / "data_quality_log.csv", index=False)
    log.info("    %s clean rows saved to %s", f"{len(clean):,}", _rel(config.CLEAN_CSV))

    log.info("3/7 Loading cleaned CSV into SQLite")
    clean_from_csv = loading.load_clean_csv(config.CLEAN_CSV)  # SQL side starts from the saved file
    database.build_database(clean_from_csv, config.DB_PATH)

    log.info("4/7 Computing pandas analysis tables")
    tables = analysis.build_tables(clean)
    for name, table in tables.items():
        table.to_csv(config.TABLES_DIR / f"{name}.csv", index=False)
    log.info("    %d tables written to %s", len(tables), _rel(config.TABLES_DIR))

    log.info("5/7 Running SQL scripts and reconciling with pandas")
    sql_results = database.run_sql_scripts(config.DB_PATH, config.SQL_DIR)
    val = validation.validate_all(raw, clean, tables, sql_results)
    validation.save_report(val, config.REPORTS_DIR / "validation_report.json")
    s = val["summary"]
    log.info("    %d SQL queries run; %d checks, %d passed, %d failed", len(sql_results), s["total_checks"], s["passed"], s["failed"])

    if not args.skip_charts:
        log.info("6/7 Drawing charts")
        from src import visualization as viz
        viz.plot_monthly_trend(tables["monthly_trend"], config.CHARTS_DIR / "01_monthly_sales_profit_trend.png")
        viz.plot_subcategory_profit(tables["subcategory_performance"], config.CHARTS_DIR / "02_subcategory_profit_losses.png")
        viz.plot_region_comparison(tables["region_performance"], config.CHARTS_DIR / "03_region_sales_profit.png")
        viz.plot_discount_profitability(tables["discount_band_summary"], config.CHARTS_DIR / "04_discount_band_profitability.png")
        viz.plot_sales_vs_profit_subcategory(tables["subcategory_performance"], config.CHARTS_DIR / "05_subcategory_sales_vs_profit.png")
    else:
        log.info("6/7 Charts skipped")

    log.info("7/7 Writing findings report")
    (config.REPORTS_DIR / "findings_report.md").write_text(report.build_findings_report(clean, tables), encoding="utf-8")

    if not s["all_passed"]:
        failed = [c for c in val["checks"] if not c["passed"]][:10]
        log.error("VALIDATION FAILED. First failures: %s", failed)
        return 1
    k = tables["kpis_overall"].iloc[0]
    log.info("DONE. sales=%s profit=%s margin=%.2f%% orders=%s customers=%s",
             f"{k['total_sales']:,.2f}", f"{k['total_profit']:,.2f}", k["profit_margin_pct"],
             f"{int(k['total_orders']):,}", f"{int(k['total_customers']):,}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (FileNotFoundError, loading.SchemaError, cleaning.DataQualityError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
