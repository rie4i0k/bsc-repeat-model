# BSC Repeat Customer Value Model

**Puts a rupee value on each point where first-time buyers drop off, and ranks which fix pays back fastest.**

[![Live demo](https://img.shields.io/badge/live%20demo-open%20the%20app-2F5D62?style=for-the-badge)](https://bsc-repeat-model.streamlit.app)
&nbsp; [![Download the Excel model](https://img.shields.io/badge/download-Excel%20model-B08D57?style=for-the-badge)](https://github.com/rie4i0k/bsc-repeat-model/raw/main/excel/BSC_Repeat_Customer_Value_Model_SYNTHETIC_SAMPLE.xlsx)
&nbsp; [![Companion project: Customer Drop-off Audit](https://img.shields.io/badge/companion-Customer%20Drop--off%20Audit-2F5D62?style=for-the-badge)](https://github.com/rie4i0k/bsc-cx-audit)

> Independent portfolio project by Riya R Kamath. Not affiliated with or endorsed by Bombay Shaving Company. Uses public information and synthetic sample data.

> **SYNTHETIC SAMPLE DATA.** The issue rates this model reads today are invented, and every rupee assumption is illustrative. Nothing in the app or screenshots is a finding about, or a figure from, Bombay Shaving Company.

---

## 1. The business question

**How can BSC turn more first-time buyers into repeat customers?**

BSC's parent company grew revenue 139% to ₹634.7 Cr in FY26 and spent ₹158 Cr on advertising. Customers who come back on their own reduce how much has to be spent on finding new ones, so a bad first experience costs more than the refund: it also costs the repeat orders that never happen and the marketing spend needed to replace that customer. This model adds those costs up for each drop-off point and ranks candidate fixes by how quickly they pay for themselves.

## 2. How the two projects connect

The [**Customer Drop-off Audit**](https://github.com/rie4i0k/bsc-cx-audit) ([live app](https://bsc-cx-audit.streamlit.app)) finds where first-time buyers drop off and publishes `issue_rates.csv`. This model reads that file directly from the audit repo, prices each drop-off point and ranks the fixes. After a fix, the audit is re-run and the *Before vs after* tab measures the value recovered.

```mermaid
flowchart LR
    A["Customer Drop-off Audit"] -->|issue_rates.csv| B["Repeat Customer Value Model<br/>(this repo)"]
    B -->|ranked fixes| C["Fix the top<br/>drop-off point"]
    C --> D["Re-audit"]
    D -->|new issue_rates.csv| B
```

## 3. The Excel model (start here)

**[Download the Excel model](https://github.com/rie4i0k/bsc-repeat-model/raw/main/excel/BSC_Repeat_Customer_Value_Model_SYNTHETIC_SAMPLE.xlsx)** (`excel/BSC_Repeat_Customer_Value_Model_SYNTHETIC_SAMPLE.xlsx`). It opens in Excel, Google Sheets or Numbers.

- **Assumptions:** every input in blue (order value, margin, repeat rates, acquisition cost, buyer volumes, candidate fixes). Change one and everything recalculates.
- **Issue Rates:** the audit's output.
- **Model:** one row per category × channel × issue, with the four formulas below written as real Excel formulas.
- **Fix Ranking:** monthly saving, annual saving and payback for each fix, ranked, with the top fix highlighted.
- **Read Me:** the method in plain English.

The test suite recalculates the workbook and checks it has no formula errors and matches the Python model to the rupee.

## 4. The interactive app

| Tab | What you see |
|---|---|
| **Overview** | The business question, how it links to the audit, and the four formulas in plain English. |
| **Cost of each drop-off** | Monthly cost by issue (split into direct cost, lost repeat margin and replacement cost), a treemap by issue → category → channel, and the ten costliest drop-off points. Everything updates as you move the sidebar sliders. |
| **What to fix first** | Candidate fixes ranked by payback or annual saving, the top fix highlighted, and a one-sentence takeaway written from the numbers. |
| **How sure are we?** | Sensitivity check: repeat-rate drop, order value and acquisition cost each moved ±25%. A tornado chart, and a plain message saying whether the top fix stays the same. |
| **Before vs after** | Upload two `issue_rates.csv` files (before and after a fix) to see the change in issue rates and the value recovered. This closes the loop. |
| **Download** | An Excel workbook with live formulas (see below), plus CSVs of the cost table and ranking. |

The same model also runs as an interactive web app: **[open the live app](https://bsc-repeat-model.streamlit.app)** (no sign-in needed; if it has been idle it takes about 30 seconds to wake up). Every assumption is a slider or input in the sidebar, preloaded from [`config/assumptions.yaml`](config/assumptions.yaml), with a **Reset to defaults** button.

![Cost of each drop-off](docs/cost.png)
![What to fix first](docs/fix_first.png)
![How sure are we? Sensitivity tornado chart](docs/sensitivity.png)

## 5. Method and formulas, in plain English

For every product category × channel × issue in the audit file:

- **Rate used** = audit issue rate × *review bias adjustment*. Public reviews over-represent unhappy buyers, so review-based rates are scaled down (default 0.25; set it to 1 for test-order or internal data).
- **Affected buyers** = first-time buyers per month × rate used.

1. **Direct cost** = affected buyers × (refund cost + reshipping cost). Refund cost is a share of order value, averaged across all affected buyers.
2. **Lost repeat value** = lost repeat customers × orders per year × average order value × gross margin, where *lost repeat customers* = affected buyers × baseline repeat rate × repeat-rate drop.
3. **Replacement acquisition cost** = lost repeat customers × customer acquisition cost.
4. **Total monthly cost** = 1 + 2 + 3. "Monthly" means the cost created by one month of first-time buyers.

For each candidate fix (which targets an issue, category and channel, or "All"):

- **Monthly saving** = total monthly cost of the rows it targets × expected issue reduction.
- **Payback (months)** = fix cost ÷ monthly saving. **Annual saving** = monthly saving × 12.
- Fixes are ranked by payback (default) or annual saving. The table also shows how much of each fix's value rests on low-sample audit cells.

Every number lives in [`config/assumptions.yaml`](config/assumptions.yaml), each with a description and a `source` (a public URL, or "my assumption"). No numbers are hard-coded in [`src/model.py`](src/model.py), and the formulas are unit-tested against hand-worked examples in [`tests/test_model.py`](tests/test_model.py).

### How the workbook is built

The app's Download tab and `scripts/build_excel.py` build a workbook with **Read Me**, **Assumptions** (blue cells are inputs), **Issue Rates**, **Model** and **Fix Ranking** sheets. Model and Fix Ranking use real Excel formulas (`SUMIFS`, `RANK`, etc.) that point at the Assumptions sheet, so a finance reviewer can change an input in Excel and watch it flow through. The test suite recalculates the workbook and checks it has no `#REF!`, `#DIV/0!` or `#VALUE!` errors and matches the Python model to the rupee.

## 6. Using it with real data

1. Run the [audit](https://github.com/rie4i0k/bsc-cx-audit) on hand-collected public reviews and test orders, and download its `issue_rates.csv`.
2. Upload it here (**Upload a CSV** in the sidebar, and tick *This file is built from real data*), or publish it to the audit repo so this app picks it up automatically.
3. Replace the illustrative assumptions in the sidebar or in `config/assumptions.yaml` with better figures, and record the source of each.
4. Edit the candidate fixes (sidebar → *Candidate fixes*): name, target, one-off cost and expected reduction.
5. After a fix goes live, re-run the audit and compare the two files in **Before vs after**.

Run it locally (Python 3.11):

```bash
pip install -r requirements.txt
streamlit run app.py
```

```bash
python -m pytest                      # tests
pip install formulas && python -m pytest -m slow   # also recalculates the Excel workbook
```

## 7. Limitations

- **Assumption-driven.** The rupee values are only as good as the assumptions. The defaults are illustrative, not BSC's figures. Use the sensitivity tab to see which ones matter.
- **Small samples upstream.** Issue rates from cells with few reviews are noisy. The ranking shows how much of each fix's value depends on them.
- **Public reviews skew negative.** The review bias adjustment is a single, transparent correction, not a precise one.
- **Simple economics.** One year of lost repeat margin, no discounting, no interaction between fixes, and expected reductions are estimates until the re-audit measures them.
- **Synthetic sample data.** The bundled files and the audit's current output are invented to demonstrate the method.

## 8. Project structure

```
app.py                  Streamlit app
src/model.py            the four formulas, fix ranking, sensitivity, before/after
src/excel.py            Excel workbook with live formulas
src/data.py             reads issue_rates.csv from GitHub / upload / sample
src/ui.py               shared look and feel
excel/                  the Excel model (default assumptions, synthetic sample)
scripts/build_excel.py  rebuilds it
config/assumptions.yaml every input, with description and source
config/settings.yaml    audit URL, links, sensitivity settings
data/sample/            SYNTHETIC issue rates (before and after a fix)
tests/                  pytest suite
```

## About me

Built by **Riya R Kamath**, BBA (Finance), Manipal Academy of Higher Education. [linkedin.com/in/riyarkamath](https://linkedin.com/in/riyarkamath)

Licensed under the [MIT License](LICENSE).
