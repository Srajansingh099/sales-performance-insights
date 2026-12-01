"""Documentation audit: README links, README figures vs generated tables, notebook hygiene."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from src import config

ROOT = config.PROJECT_ROOT
README = ROOT / "README.md"
NOTEBOOKS = sorted((ROOT / "notebooks").glob("*.ipynb"))
needs_outputs = pytest.mark.skipif(not (config.TABLES_DIR / "kpis_overall.csv").exists(),
                                   reason="run `python run_analysis.py` first")


def _links(md_text):
    out = []
    for target in re.findall(r"\]\(([^)\s]+)\)", md_text):
        if not target.startswith(("http://", "https://", "#", "mailto:")):
            out.append(target.split("#")[0])
    return out


@pytest.mark.parametrize("doc", [README, ROOT / "data" / "raw" / "README.md",
                                 config.REPORTS_DIR / "findings_report.md"])
def test_relative_links_resolve(doc):
    if not doc.exists():
        pytest.skip(f"{doc.name} not generated yet")
    broken = [t for t in _links(doc.read_text(encoding="utf-8")) if not (doc.parent / t).exists()]
    assert not broken, broken


def test_readme_backticked_paths_exist():
    text = README.read_text(encoding="utf-8")
    candidates = set(re.findall(r"`((?:outputs|sql|src|notebooks|tests|data)/[^`\s*]+\.\w+)`", text))
    missing = [p for p in candidates if not (ROOT / p).exists() and "superstore.db" not in p
               and "superstore_clean" not in p]
    assert not missing, missing


@needs_outputs
def test_readme_figures_match_generated_tables():
    text = README.read_text(encoding="utf-8")
    k = pd.read_csv(config.TABLES_DIR / "kpis_overall.csv").iloc[0]
    expected = [f"{k.total_sales:,.2f}", f"{k.total_profit:,.2f}", f"{k.profit_margin_pct:.2f}%",
                f"{int(k.total_orders):,}", f"{int(k.total_customers):,}", f"{int(k.units_sold):,}",
                f"{k.avg_order_value:,.2f}", f"{k.avg_order_profit:,.2f}",
                f"{int(k.loss_making_orders):,} ({k.loss_making_order_pct:.1f}%)", f"{int(k.row_count):,}"]
    for _, r in pd.read_csv(config.TABLES_DIR / "kpis_yearly.csv").iterrows():
        expected += [f"| {int(r.order_year)} | {r.sales:,.0f} | {r.profit:,.0f} | {r.profit_margin_pct:.1f}% |"]
    for _, r in pd.read_csv(config.TABLES_DIR / "discount_band_summary.csv").iterrows():
        expected += [f"| {r.discount_band} | {int(r.rows):,} | {r.profit_margin_pct:.1f}% | {r.loss_row_pct:.0f}% |"]
    reg = pd.read_csv(config.TABLES_DIR / "region_performance.csv").set_index("region")
    expected += [f"{reg.loc['Central', 'profit_margin_pct']:.1f}%", f"{reg.loc['West', 'profit_margin_pct']:.1f}%",
                 f"{reg.loc['Central', 'pct_sales_with_discount_over_20']:.1f}%",
                 f"{reg.loc['West', 'pct_sales_with_discount_over_20']:.1f}%"]
    missing = [e for e in expected if e not in text]
    assert not missing, missing


@needs_outputs
def test_readme_validation_claim_matches_report():
    val = json.loads((config.REPORTS_DIR / "validation_report.json").read_text())
    assert f"{val['summary']['total_checks']:,} comparisons" in README.read_text(encoding="utf-8")
    assert val["summary"]["all_passed"]


def test_readme_embedded_charts_exist():
    imgs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", README.read_text(encoding="utf-8"))
    assert len(imgs) >= 4
    for i in imgs:
        assert (ROOT / i).exists(), i


def test_requirements_are_minimal_and_complete():
    lines = (ROOT / "requirements.txt").read_text().splitlines()
    reqs = "\n".join(l.split("#")[0] for l in lines)  # ignore comments
    for pkg in ("pandas", "numpy", "matplotlib", "python-calamine"):
        assert pkg in reqs
    assert "seaborn" not in reqs and "scipy" not in reqs and "xlrd" not in reqs


def test_gitignore_protects_raw_and_secrets():
    gi = (ROOT / ".gitignore").read_text()
    for pattern in ("data/raw/*", "!data/raw/README.md", "__pycache__/", ".ipynb_checkpoints/", ".env", ".venv/"):
        assert pattern in gi


@pytest.mark.parametrize("nb", NOTEBOOKS, ids=lambda p: p.name)
def test_notebook_is_clean_and_executed(nb):
    data = json.loads(nb.read_text(encoding="utf-8"))
    raw_text = nb.read_text(encoding="utf-8")
    assert not re.search(r"/home/|/tmp/|/mnt/|/root/|C:\\\\|/Users/", raw_text), "machine-specific path in notebook"
    code = [c for c in data["cells"] if c["cell_type"] == "code"]
    assert code and all(c["execution_count"] for c in code), "notebook was saved without outputs"
    errors = [o for c in code for o in c.get("outputs", []) if o["output_type"] == "error"]
    assert not errors
    counts = [c["execution_count"] for c in code]
    assert counts == list(range(1, len(code) + 1)), "cells were not run top-to-bottom in a fresh kernel"


def test_two_notebooks_exist():
    assert [p.name for p in NOTEBOOKS] == ["01_exploration.ipynb", "02_business_analysis.ipynb"]


@pytest.mark.slow
@pytest.mark.skipif(not config.DEFAULT_RAW_FILE.exists(), reason="raw data not present")
@pytest.mark.parametrize("nb", NOTEBOOKS, ids=lambda p: p.name)
def test_notebook_executes_from_fresh_kernel(nb, tmp_path, monkeypatch):
    nbformat = pytest.importorskip("nbformat")
    nbclient = pytest.importorskip("nbclient")
    kernelspec = pytest.importorskip("ipykernel.kernelspec")
    # Build a throw-away kernel spec that launches THIS interpreter (sys.executable), so the notebook is
    # tested with the packages pytest itself runs with, whatever "python3" kernel the user has registered.
    kernel_name = "sales_insights_test_kernel"
    kernelspec.write_kernel_spec(str(tmp_path / "kernels" / kernel_name))
    monkeypatch.setenv("JUPYTER_PATH", str(tmp_path))
    node = nbformat.read(nb, as_version=4)
    for c in node.cells:  # discard saved outputs so we really re-execute
        if c.cell_type == "code":
            c.outputs, c.execution_count = [], None
    probe = nbformat.v4.new_code_cell("import sys; print('KERNEL_EXE=' + sys.executable)")
    node.cells.append(probe)
    nbclient.NotebookClient(node, timeout=600, kernel_name=kernel_name,
                            resources={"metadata": {"path": str(nb.parent)}}).execute()  # raises on any error
    assert all(c.execution_count for c in node.cells if c.cell_type == "code")
    import sys
    assert f"KERNEL_EXE={sys.executable}" in "".join(o.get("text", "") for o in probe.outputs)
