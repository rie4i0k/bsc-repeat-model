# BSC Repeat Customer Value Model

**What does each bad first experience cost in rupees, and which fix pays for itself fastest?**

[![Live demo](https://img.shields.io/badge/live%20demo-open%20the%20app-2F5D62?style=for-the-badge)](https://bsc-repeat-model.streamlit.app)
&nbsp; [![Download the Excel model](https://img.shields.io/badge/download-Excel%20model-B08D57?style=for-the-badge)](https://github.com/rie4i0k/bsc-repeat-model/raw/main/excel/BSC_Repeat_Customer_Value_Model_SYNTHETIC_SAMPLE.xlsx)
&nbsp; [![Part 1: Customer Drop-off Audit](https://img.shields.io/badge/part%201-Customer%20Drop--off%20Audit-2F5D62?style=for-the-badge)](https://github.com/rie4i0k/bsc-cx-audit)

> Independent portfolio project by Riya R Kamath. Not affiliated with or endorsed by Bombay Shaving Company. Uses public information and synthetic sample data.

> **SYNTHETIC SAMPLE DATA.** The problem rates this model reads today are made up, and every rupee assumption is illustrative. Nothing here is a finding about, or a figure from, Bombay Shaving Company.

---

## In one minute

**The question.** How can BSC turn more first-time buyers into repeat customers?

**Why it matters.** BSC's parent company grew revenue 139% to ₹634.7 Cr in FY26 and spent ₹158 Cr on advertising. When a first order goes wrong, the cost isn't just the refund. The buyer may never order again, so the brand also loses their future orders and has to pay to win a new customer in their place.

**What this project does.** It takes the problems found in [Part 1, the Customer Drop-off Audit](https://github.com/rie4i0k/bsc-cx-audit), and for each one adds up three costs:
1. **The direct cost**: refunds and reshipping.
2. **The lost future orders**: profit from repeat purchases that never happen.
3. **The replacement cost**: what it costs to win a new customer in their place.

Then it ranks possible fixes by **how many months each takes to pay for itself**.

---

## How to explore it, step by step

You can use the **live app** (click the button at the top, nothing to install) or the **Excel model** (same maths, as a spreadsheet).

### In the live app

**Step 1. Open the app** at [bsc-repeat-model.streamlit.app](https://bsc-repeat-model.streamlit.app).
If nobody has used it for a while it shows a "wake up" button. Click it and wait about 30 seconds.

**Step 2. Read the Overview tab.** It explains the question, how this links to Part 1, and the three costs in plain English. By default the app reads Part 1's latest results straight from GitHub.

**Step 3. Open "Cost of each drop-off".** This shows **which problems cost the most per month**.
- The bar chart splits each problem's cost into its three parts.
- The box chart (a *treemap*) breaks it down further: problem → product → channel. **Bigger box = bigger cost.**
- A table lists the ten costliest spots.

![Cost of each drop-off](docs/cost.png)

**Step 4. Open "What to fix first".** This is the main result. Each possible fix is listed with its one-off cost, the money it saves per month and per year, and its **payback time in months**. The top fix is highlighted, with a one-sentence takeaway written from the numbers.

![What to fix first](docs/fix_first.png)

**Step 5. Open "How sure are we?"** Some inputs are guesses, so this tab moves the three most important ones up and down by 25% and shows how much the answer changes. **Longer bars = that guess matters more.** A message says whether the top fix stays the same.

![How sure are we?](docs/sensitivity.png)

**Step 6. Open "Before vs after".** After a fix is made, Part 1 is run again. This tab compares the old and new results and shows how much value the fix recovered. It shows a sample comparison by default, and you can upload your own two files.

**Step 7. Try changing the assumptions.** The sidebar on the left holds every input: order value, profit margin, how many buyers come back, cost of winning a customer, buyers per month, and the list of possible fixes. Change any of them and every chart updates. **Reset to defaults** puts everything back.

**Step 8. Open "Download"** to get the Excel model and the results as CSV files.

### In the Excel model

[Download it here](https://github.com/rie4i0k/bsc-repeat-model/raw/main/excel/BSC_Repeat_Customer_Value_Model_SYNTHETIC_SAMPLE.xlsx). It opens in Excel, Google Sheets or Numbers. Go through the tabs in this order:

| Step | Sheet | What you'll find |
|---|---|---|
| 1 | **Read Me** | What the model does, in plain English. |
| 2 | **Fix Ranking** | The main result: fixes ranked by payback, with the top one highlighted. |
| 3 | **Model** | One row per product × channel × problem, showing each cost as a live formula. |
| 4 | **Assumptions** | Every input. **Blue cells are editable**: change one and the whole model recalculates. |
| 5 | **Issue Rates** | The problem rates that came from Part 1. |

---

## How it works, step by step

Here is the maths for **one** problem, using simple example numbers.

> **Example inputs** (made up, for illustration):
> 10,000 first-time buyers a month · 20% of them mention a late delivery in reviews · average order ₹450 · profit margin 60% · 35% of buyers normally come back · repeat buyers order 3 times a year · ₹600 to win a new customer

**Step 1. Correct for unhappy reviewers.** People with a bad experience write more reviews, so a review rate overstates the real rate. The model scales it down (by default to a quarter).
> 20% × 0.25 = **5%** of buyers really had the problem.

**Step 2. Count the affected buyers.**
> 10,000 × 5% = **500 buyers** a month.

**Step 3. Direct cost** (refunds and reshipping). On average, refunds cost 10% of the order value, plus ₹40 to reship.
> 500 × (10% × ₹450 + ₹40) = 500 × ₹85 = **₹42,500**

**Step 4. How many repeat customers are lost?** Normally 35% would come back. A bad experience is assumed to halve that.
> 500 × 35% × 50% = **87.5 customers** who would have come back, but won't.

**Step 5. Lost future profit.**
> 87.5 × 3 orders × ₹450 × 60% margin = **₹70,875**

**Step 6. Replacement cost** (winning new customers in their place).
> 87.5 × ₹600 = **₹52,500**

**Step 7. Add it up.**
> ₹42,500 + ₹70,875 + ₹52,500 = **₹1,65,875 a month**

**Step 8. Rank the fixes.** Say a fix costs ₹5 lakh and cuts this problem in half.
> Monthly saving = ₹1,65,875 × 50% = **₹82,938**
> Payback = ₹5,00,000 ÷ ₹82,938 ≈ **6 months**

The model does this for every product × channel × problem, then ranks the fixes. The fastest payback goes first.

Every input lives in [`config/assumptions.yaml`](config/assumptions.yaml) with a description and a source. Nothing is hidden in the code.

---

## How the two projects connect

```mermaid
flowchart LR
    A["1. Drop-off audit<br/>finds where buyers drop off"] -->|issue_rates.csv| B["2. This model<br/>puts a ₹ cost on each problem"]
    B -->|ranked list of fixes| C["3. Fix the<br/>top problem"]
    C --> D["4. Run the<br/>audit again"]
    D -->|new issue_rates.csv| B
```

---

## What to keep in mind

- **The answer is only as good as the assumptions.** The defaults are illustrative, not BSC's figures. The "How sure are we?" tab shows which ones matter most.
- **Small samples upstream.** Some problem rates come from only a few reviews. The ranking shows how much of each fix's value depends on them.
- **The review correction is rough.** It's a single, visible adjustment, not a precise one.
- **Simple economics.** One year of lost repeat profit, no discounting, and fixes are treated separately. The expected effect of a fix is a guess until the re-audit measures it.
- **Sample data is made up** to demonstrate the method.

---

## For technical readers

<details>
<summary><b>Run it on your own computer</b></summary>

Needs Python 3.11.

```bash
pip install -r requirements.txt
streamlit run app.py                                  # the app
python -m pytest                                      # tests
pip install formulas && python -m pytest -m slow      # also recalculates the Excel model
python scripts/build_excel.py                         # rebuild the Excel model
```

19 tests in total, including the formulas checked against hand-worked examples.
</details>

<details>
<summary><b>Use it with real data</b></summary>

1. Run the [audit](https://github.com/rie4i0k/bsc-cx-audit) on hand-collected reviews and test orders, and download its `issue_rates.csv`.
2. Upload it here (sidebar → **Upload a CSV**, and tick *This file is built from real data*), or publish it to the audit repo so this app picks it up automatically.
3. Replace the illustrative assumptions in the sidebar or in `config/assumptions.yaml`, and record the source of each.
4. Edit the candidate fixes (sidebar → *Candidate fixes*): name, target, one-off cost and expected reduction.
5. After a fix goes live, re-run the audit and compare the two files in **Before vs after**.
</details>

<details>
<summary><b>Formulas used</b></summary>

For every product × channel × problem:

- Rate used = audit issue rate × review bias adjustment (default 0.25; use 1 for test-order or internal data)
- Affected buyers = first-time buyers per month × rate used
- **Direct cost** = affected × (refund % × order value + reshipping cost)
- Lost repeat customers = affected × baseline repeat rate × repeat-rate drop
- **Lost repeat value** = lost repeat customers × orders per year × order value × gross margin
- **Replacement cost** = lost repeat customers × customer acquisition cost
- **Total monthly cost** = direct + lost repeat value + replacement

For each fix (targeting a problem, product and channel, or "All"):

- Monthly saving = total monthly cost of the targeted rows × expected reduction
- Payback (months) = fix cost ÷ monthly saving; annual saving = monthly saving × 12

The Excel model uses the same formulas as live Excel formulas (`SUMIFS`, `RANK` and so on), and the tests check it matches the Python model to the rupee with no formula errors.
</details>

<details>
<summary><b>What's in each folder</b></summary>

```
app.py                   the web app
src/model.py             the cost formulas, fix ranking, sensitivity, before/after
src/data.py              reads issue_rates.csv from GitHub, an upload or the sample
src/excel.py             builds the Excel model
src/ui.py                shared look and feel
config/assumptions.yaml  every input, with description and source
config/settings.yaml     audit URL, links, sensitivity settings
data/sample/             SYNTHETIC problem rates (before and after a fix)
excel/                   the Excel model
scripts/build_excel.py   rebuilds it
tests/                   automated tests
```
</details>

---

## About me

Built by **Riya R Kamath**, BBA (Finance), Manipal Academy of Higher Education. [linkedin.com/in/riyarkamath](https://linkedin.com/in/riyarkamath)

Licensed under the [MIT License](LICENSE).
