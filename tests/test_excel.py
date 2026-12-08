import io

import pytest
from openpyxl import load_workbook

from src.data import load_sample
from src.excel import build_workbook
from src.model import load_assumptions, run

A = load_assumptions()
RATES = load_sample()
XLSX = build_workbook(RATES, A, {"data_source": "synthetic_sample"}, synthetic=True)


def test_sheets_and_formulas():
    wb = load_workbook(io.BytesIO(XLSX))
    assert wb.sheetnames == ["Read Me", "Assumptions", "Issue Rates", "Model", "Fix Ranking"]
    model = wb["Model"]
    # every model cell after the issue rate is a formula, not a pasted value
    for col in "EFGHIJKLMNO":
        assert str(model[f"{col}2"].value).startswith("="), col
    assert "Assumptions!" in model["K2"].value
    assert str(wb["Fix Ranking"]["G2"].value).startswith("=SUMIFS(")
    # inputs are blue
    assert wb["Assumptions"]["B5"].font.color.rgb.endswith("0000FF")


def test_no_error_literals_written():
    wb = load_workbook(io.BytesIO(XLSX))
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith(("#REF", "#DIV", "#VALUE", "#N/A")))


@pytest.mark.slow
def test_recalculated_workbook_matches_python(tmp_path):
    """Recalculate every formula (no Excel needed) and compare with the Python model."""
    formulas = pytest.importorskip("formulas")
    p = tmp_path / "m.xlsx"
    p.write_bytes(XLSX)
    sol = formulas.ExcelModel().loads(str(p)).finish().calculate()

    def get(sheet, cell):
        for k, v in sol.items():
            if k.upper().endswith(f"{sheet.upper()}'!{cell}"):
                return v.value[0][0]
        raise KeyError(cell)

    for v in sol.values():
        for x in getattr(v, "value", [[None]]).ravel() if hasattr(getattr(v, "value", None), "ravel") else []:
            assert not str(x).startswith("#"), x
    costs, ranking = run(RATES, A)
    n = len(RATES)
    assert get("Model", f"O{n + 2}") == pytest.approx(costs["total_monthly_cost"].sum())
    by_name = ranking.set_index("fix_name")
    for i in range(len(A["fixes"])):
        name = get("Fix Ranking", f"A{i + 2}")
        assert get("Fix Ranking", f"I{i + 2}") == pytest.approx(by_name.loc[name, "annual_saving"])
        assert get("Fix Ranking", f"K{i + 2}") == by_name.loc[name, "payback_rank"]
