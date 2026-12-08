"""Build the downloadable Excel workbook.

Sheets: Read Me, Assumptions (blue = inputs), Issue Rates, Model, Fix Ranking.
Model and Fix Ranking use real Excel formulas that point at Assumptions, so
changing a blue cell in Excel recalculates everything, just like the app.
"""
from __future__ import annotations

import io

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from src.model import ALL, ISSUE_LABELS, PER_CATEGORY, SCALARS, buyers_for, per_cat
from src.ui import DISCLAIMER

INPUT = Font(name="Calibri", color="0000FF")              # blue = input (finance convention)
FORMULA = Font(name="Calibri", color="000000")
BOLD = Font(name="Calibri", bold=True, color="141414")
HEAD = Font(name="Calibri", bold=True, color="FFFFFF")
TITLE = Font(name="Georgia", bold=True, size=16, color="141414")
HEAD_FILL = PatternFill("solid", fgColor="141414")
INPUT_FILL = PatternFill("solid", fgColor="FBF7EE")
TOP_FILL = PatternFill("solid", fgColor="EFE3CC")
THIN = Border(bottom=Side(style="thin", color="D9D4CC"))
RUPEE = '"₹"#,##0'
PCT = "0.0%"
NUM = "#,##0"
DEC = "0.0"

SCALAR_LABELS = {
    "review_bias_adjustment": "Review bias adjustment",
    "repeat_rate_drop_if_issue": "Repeat-rate drop if issue (relative)",
    "orders_per_repeat_customer_per_year": "Orders per repeat customer per year",
    "customer_acquisition_cost": "Customer acquisition cost (₹)",
    "refund_cost_pct": "Refund cost (% of AOV)",
    "reshipping_cost": "Reshipping cost per affected buyer (₹)",
}
SCALAR_FMT = {"review_bias_adjustment": "0.00", "repeat_rate_drop_if_issue": "0%",
              "orders_per_repeat_customer_per_year": DEC, "customer_acquisition_cost": RUPEE,
              "refund_cost_pct": "0%", "reshipping_cost": RUPEE}


def _header(ws: Worksheet, row: int, labels: list[str], col: int = 1) -> None:
    for i, text in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=text)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")


def _widths(ws: Worksheet, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build_workbook(rates: pd.DataFrame, a: dict, meta: dict, synthetic: bool, months_per_year: int = 12) -> bytes:
    wb = Workbook()

    # ------------------------------------------------------------ Read Me
    rm = wb.active
    rm.title = "Read Me"
    lines = [
        ("BSC Repeat Customer Value Model", TITLE),
        ("BSC Growth Lab · " + DISCLAIMER, Font(italic=True, color="5C574F")),
        ("", None),
        ("SYNTHETIC SAMPLE DATA: the issue rates in this file are invented to demonstrate the method. "
         "They are not findings about Bombay Shaving Company." if synthetic else
         "Issue rates come from a hand-collected audit of public reviews and test orders.", BOLD),
        ("Results depend entirely on the assumptions. Every assumption is an editable blue cell.", None),
        ("", None),
        ("How the sheets connect", BOLD),
        ("Assumptions: every input. Blue text = input you can change. Black = formula.", None),
        ("Issue Rates: the audit output (issue_rates.csv) from the BSC Customer Drop-off Audit.", None),
        ("Model: one row per category × channel × issue. All columns after Issue rate are formulas.", None),
        ("Fix Ranking: monthly saving, annual saving and payback for each candidate fix, with ranks.", None),
        ("", None),
        ("The formulas, in plain English", BOLD),
        ("Rate used = audit issue rate × review bias adjustment (reviews over-represent unhappy buyers).", None),
        ("Affected buyers = monthly first-time buyers × rate used.", None),
        ("1. Direct cost = affected × (refund cost % × AOV + reshipping cost).", None),
        ("2. Lost repeat value = lost repeat customers × orders per year × AOV × gross margin, "
         "where lost repeat customers = affected × baseline repeat rate × repeat-rate drop.", None),
        ("3. Replacement acquisition cost = lost repeat customers × CAC.", None),
        ("4. Total monthly cost = 1 + 2 + 3.", None),
        ("Per fix: monthly saving = targeted total cost × expected reduction; payback months = fix cost ÷ monthly "
         "saving; annual saving = monthly saving × 12.", None),
        ("", None),
        (f"Audit data source: {meta.get('data_source', 'unknown')} · generated {meta.get('generated_at', 'n/a')}", None),
    ]
    for i, (text, font) in enumerate(lines, start=1):
        c = rm.cell(row=i, column=1, value=text)
        if font:
            c.font = font
        c.alignment = Alignment(wrap_text=True, vertical="top")
    rm.column_dimensions["A"].width = 120

    # ------------------------------------------------------------ Assumptions
    ws = wb.create_sheet("Assumptions")
    ws["A1"], ws["A1"].font = "Assumptions", TITLE
    ws["A2"] = "Blue cells are inputs. Change them and every formula in Model and Fix Ranking updates."
    ws["A2"].font = Font(italic=True, color="5C574F")

    _header(ws, 4, ["Global input", "Value", "Key"])
    scalar_ref = {}
    for i, key in enumerate(SCALARS, start=5):
        ws.cell(row=i, column=1, value=SCALAR_LABELS[key]).border = THIN
        c = ws.cell(row=i, column=2, value=float(a[key]))
        c.font, c.fill, c.number_format = INPUT, INPUT_FILL, SCALAR_FMT[key]
        ws.cell(row=i, column=3, value=key).font = Font(color="5C574F", size=9)
        scalar_ref[key] = f"Assumptions!$B${i}"
    mpy_row = 5 + len(SCALARS)
    ws.cell(row=mpy_row, column=1, value="Months per year")
    c = ws.cell(row=mpy_row, column=2, value=months_per_year)
    c.font, c.fill = INPUT, INPUT_FILL
    scalar_ref["months"] = f"Assumptions!$B${mpy_row}"

    # Per-category table: every category in the data plus those in the YAML
    cats = sorted(set(rates["product_category"]) | {k for k in a["average_order_value"] if k != "default"})
    cat_head = mpy_row + 2
    _header(ws, cat_head, ["Product category", "AOV (₹)", "Gross margin", "Baseline repeat rate"])
    cat_first = cat_head + 1
    for i, cat in enumerate(cats, start=cat_first):
        ws.cell(row=i, column=1, value=cat).border = THIN
        for j, (key, fmt) in enumerate(zip(PER_CATEGORY, [RUPEE, "0%", "0%"]), start=2):
            c = ws.cell(row=i, column=j, value=per_cat(a, key, cat))
            c.font, c.fill, c.number_format = INPUT, INPUT_FILL, fmt
    cat_last = cat_first + len(cats) - 1
    cat_rng = lambda col: f"Assumptions!${col}${cat_first}:${col}${cat_last}"  # noqa: E731

    # Buyers table: one row per category x channel present in the data
    cells = rates[["product_category", "channel_type"]].drop_duplicates().sort_values(
        ["product_category", "channel_type"]).values.tolist()
    buy_head = cat_last + 2
    _header(ws, buy_head, ["Product category", "Channel", "Monthly first-time buyers"])
    buy_first = buy_head + 1
    for i, (cat, ch) in enumerate(cells, start=buy_first):
        ws.cell(row=i, column=1, value=cat).border = THIN
        ws.cell(row=i, column=2, value=ch).border = THIN
        c = ws.cell(row=i, column=3, value=buyers_for(a, cat, ch))
        c.font, c.fill, c.number_format = INPUT, INPUT_FILL, NUM
    buy_last = buy_first + max(len(cells), 1) - 1
    buy_rng = lambda col: f"Assumptions!${col}${buy_first}:${col}${buy_last}"  # noqa: E731

    # Fixes table
    fixes = a["fixes"].dropna(subset=["fix_name"]).reset_index(drop=True)
    fix_head = buy_last + 2
    _header(ws, fix_head, ["Fix name", "Target issue", "Target category", "Target channel",
                           "Fix cost (₹)", "Expected issue reduction"])
    fix_first = fix_head + 1
    for i, f in fixes.iterrows():
        r = fix_first + i
        for j, key in enumerate(["fix_name", "issue_type", "product_category", "channel_type"], start=1):
            c = ws.cell(row=r, column=j, value=str(f[key]))
            c.font, c.fill = INPUT, INPUT_FILL
        c = ws.cell(row=r, column=5, value=float(f["fix_cost"]))
        c.font, c.fill, c.number_format = INPUT, INPUT_FILL, RUPEE
        c = ws.cell(row=r, column=6, value=float(f["expected_issue_reduction_pct"]))
        c.font, c.fill, c.number_format = INPUT, INPUT_FILL, "0%"
    ws.cell(row=fix_first + len(fixes) + 1, column=1,
            value=f'Use "{ALL}" in a target column to cover every issue, category or channel.').font = \
        Font(italic=True, color="5C574F")
    _widths(ws, [44, 24, 22, 24, 16, 22])

    # ------------------------------------------------------------ Issue Rates
    ir = wb.create_sheet("Issue Rates")
    cols = ["product_category", "channel_type", "issue_type", "issue_rate", "sample_size", "low_sample_flag"]
    _header(ir, 1, cols)
    for i, row in enumerate(rates[cols].itertuples(index=False), start=2):
        for j, v in enumerate(row, start=1):
            if j == 6:
                v = bool(v)
            elif j == 5:
                v = None if pd.isna(v) else int(v)
            c = ir.cell(row=i, column=j, value=v)
            if j == 4:
                c.number_format, c.font = PCT, INPUT
    n_rates = len(rates)
    _widths(ir, [22, 18, 24, 12, 12, 16])

    # ------------------------------------------------------------ Model
    md = wb.create_sheet("Model")
    heads = ["Category", "Channel", "Issue", "Audit issue rate", "Rate used", "Monthly first-time buyers", "AOV",
             "Gross margin", "Baseline repeat", "Affected buyers", "1. Direct cost", "Lost repeat customers",
             "2. Lost repeat value", "3. Replacement acquisition", "4. Total monthly cost"]
    _header(md, 1, heads)
    md.row_dimensions[1].height = 32
    S = scalar_ref
    for k in range(n_rates):
        r, src = k + 2, k + 2
        f = {
            1: f"='Issue Rates'!A{src}", 2: f"='Issue Rates'!B{src}", 3: f"='Issue Rates'!C{src}",
            4: f"='Issue Rates'!D{src}",
            5: f"=D{r}*{S['review_bias_adjustment']}",
            6: f"=SUMIFS({buy_rng('C')},{buy_rng('A')},A{r},{buy_rng('B')},B{r})",
            7: f"=SUMIFS({cat_rng('B')},{cat_rng('A')},A{r})",
            8: f"=SUMIFS({cat_rng('C')},{cat_rng('A')},A{r})",
            9: f"=SUMIFS({cat_rng('D')},{cat_rng('A')},A{r})",
            10: f"=F{r}*E{r}",
            11: f"=J{r}*({S['refund_cost_pct']}*G{r}+{S['reshipping_cost']})",
            12: f"=J{r}*I{r}*{S['repeat_rate_drop_if_issue']}",
            13: f"=L{r}*{S['orders_per_repeat_customer_per_year']}*G{r}*H{r}",
            14: f"=L{r}*{S['customer_acquisition_cost']}",
            15: f"=K{r}+M{r}+N{r}",
        }
        fmts = {4: PCT, 5: PCT, 6: NUM, 7: RUPEE, 8: "0%", 9: "0%", 10: NUM, 11: RUPEE, 12: DEC,
                13: RUPEE, 14: RUPEE, 15: RUPEE}
        for col, formula in f.items():
            c = md.cell(row=r, column=col, value=formula)
            c.font = FORMULA
            if col in fmts:
                c.number_format = fmts[col]
    tot = n_rates + 2
    md.cell(row=tot, column=1, value="Total").font = BOLD
    for col in (10, 11, 12, 13, 14, 15):
        L = get_column_letter(col)
        c = md.cell(row=tot, column=col, value=f"=SUM({L}2:{L}{tot - 1})")
        c.font, c.number_format = BOLD, (DEC if col == 12 else NUM if col == 10 else RUPEE)
    md.freeze_panes = "D2"
    _widths(md, [20, 16, 22, 11, 10, 13, 10, 10, 10, 12, 14, 12, 15, 15, 16])
    m_last = n_rates + 1
    mr = lambda col: f"Model!${col}$2:${col}${m_last}"  # noqa: E731

    # ------------------------------------------------------------ Fix Ranking
    fr = wb.create_sheet("Fix Ranking")
    heads = ["Fix", "Issue", "Category", "Channel", "Fix cost", "Expected reduction", "Targeted monthly cost",
             "Monthly saving", "Annual saving", "Payback (months)", "Rank by payback", "Rank by annual saving"]
    _header(fr, 1, heads)
    fr.row_dimensions[1].height = 32
    nf = len(fixes)
    last = nf + 1
    for k in range(nf):
        r, ar = k + 2, fix_first + k
        crit = lambda col: f'IF(Assumptions!{col}{ar}="{ALL}","*",Assumptions!{col}{ar})'  # noqa: E731
        f = {
            1: f"=Assumptions!A{ar}", 2: f"=Assumptions!B{ar}", 3: f"=Assumptions!C{ar}", 4: f"=Assumptions!D{ar}",
            5: f"=Assumptions!E{ar}", 6: f"=Assumptions!F{ar}",
            7: f"=SUMIFS({mr('O')},{mr('C')},{crit('B')},{mr('A')},{crit('C')},{mr('B')},{crit('D')})",
            8: f"=G{r}*F{r}",
            9: f"=H{r}*{S['months']}",
            10: f'=IF(H{r}>0,E{r}/H{r},"No saving")',
            11: f'=IF(ISNUMBER(J{r}),COUNTIFS($J$2:$J${last},"<"&J{r})+1,"-")',
            12: f"=RANK(I{r},$I$2:$I${last},0)",
        }
        fmts = {5: RUPEE, 6: "0%", 7: RUPEE, 8: RUPEE, 9: RUPEE, 10: DEC}
        for col, formula in f.items():
            c = fr.cell(row=r, column=col, value=formula)
            c.font = FORMULA
            if col in fmts:
                c.number_format = fmts[col]
    fr.cell(row=last + 2, column=1, value="Rank 1 by payback = shortest time to earn back the fix cost. "
            "Results depend on the assumptions.").font = Font(italic=True, color="5C574F")
    _widths(fr, [46, 22, 16, 16, 13, 12, 16, 14, 14, 12, 10, 12])
    fr.freeze_panes = "B2"
    # Highlight the row ranked 1 by payback (conditional so it follows edits in Excel)
    from openpyxl.formatting.rule import FormulaRule
    if nf:
        fr.conditional_formatting.add(f"A2:L{last}", FormulaRule(formula=["$K2=1"], fill=TOP_FILL, font=BOLD))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
