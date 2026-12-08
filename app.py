"""BSC Repeat Customer Value Model — Streamlit app.

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import copy
import hashlib
import html
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import ui
from src.data import SAMPLE_AFTER, fetch_from_audit, load_sample, load_upload
from src.excel import build_workbook
from src.model import (
    ALL, ISSUE_LABELS, ISSUE_TYPES, SETTINGS_PATH, before_after, inr, load_assumptions, load_yaml,
    months, run, sensitivity, takeaway, target_phrase,
)

st.set_page_config(page_title="BSC Repeat Customer Value Model", page_icon="◆", layout="wide",
                   initial_sidebar_state="auto")
ui.inject_css()
ui.register_plotly_template()

SETTINGS = load_yaml(SETTINGS_PATH)
LINKS = SETTINGS["links"]
SENS = SETTINGS["sensitivity"]
VAR_LABELS = {
    "repeat_rate_drop_if_issue": "Repeat-rate drop after an issue",
    "average_order_value": "Average order value",
    "customer_acquisition_cost": "Customer acquisition cost",
}
COMPONENTS = [("direct_cost", "Direct cost (refunds, reshipping)", ui.GREY),
              ("lost_repeat_value", "Lost repeat margin", ui.TEAL),
              ("replacement_cost", "Cost to replace lost customers", ui.BRASS)]


@st.cache_data(show_spinner=False)
def defaults() -> dict:
    return load_assumptions()


@st.cache_data(ttl=3600, show_spinner="Reading issue rates from the audit repo…")
def audit_data():
    """Cached for an hour, failures included, so a slow network is only hit once."""
    try:
        rates, meta = fetch_from_audit(SETTINGS)
        return rates, meta, None
    except Exception as e:  # network down, repo renamed, bad file
        return None, None, str(e)


def inr_ticks(lo: float, hi: float, n: int = 5) -> dict:
    """Axis ticks labelled in lakh / crore instead of Plotly's 1M / 10M."""
    span = max(hi - lo, 1.0)
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.ceil(lo / step) * step
    vals = [start + i * step for i in range(int((hi - start) // step) + 1)]
    return dict(tickvals=vals, ticktext=[inr(v) for v in vals], range=[lo, hi])


def reset_assumptions() -> None:
    for k in list(st.session_state.keys()):
        if str(k).startswith(("a_", "ed_")):
            del st.session_state[k]


ui.header("Repeat Customer Value Model")
D = defaults()

# ------------------------------------------------------------------ data source
with st.sidebar:
    st.markdown("### Input")
    source = st.radio("Issue rates from", ["Audit repo (GitHub)", "Upload a CSV", "Bundled sample"],
                      help="The audit repo publishes issue_rates.csv. Its current version is built from synthetic data.")
    rates, synthetic, source_note = None, True, ""
    if source == "Audit repo (GitHub)":
        rates, meta, err = audit_data()
        if err is None:
            synthetic = meta.get("data_source") != "real"
            source_note = "Live from the audit repo"
        else:
            st.warning("Could not reach the audit repo, so the bundled sample is shown instead.")
    elif source == "Upload a CSV":
        up = st.file_uploader("issue_rates.csv", type="csv")
        st.caption("Export it from the audit app, or use the same columns.")
        real = st.checkbox("This file is built from real data", value=False)
        if up is not None:
            try:
                rates = load_upload(up)
                synthetic = not real
                meta = {"data_source": "real" if real else "synthetic_sample", "generated_at": "uploaded"}
                source_note = "Uploaded file"
            except Exception as e:
                st.error(f"Could not read that file: {e}")
    if rates is None:
        rates = load_sample()
        meta = {"data_source": "synthetic_sample", "generated_at": "bundled"}
        synthetic = True
        source_note = source_note or "Bundled sample"

cats = sorted(set(rates["product_category"]) | {k for k in D["average_order_value"] if k != "default"})
chans = sorted(rates["channel_type"].unique())

# ------------------------------------------------------------------ assumptions
with st.sidebar:
    st.markdown("### Assumptions")
    st.button("Reset to defaults", on_click=reset_assumptions, width="stretch")
    a = copy.deepcopy(D)

    with st.expander("Repeat behaviour", expanded=True):
        a["repeat_rate_drop_if_issue"] = st.slider(
            "Repeat-rate drop after an issue", 0.0, 1.0, D["repeat_rate_drop_if_issue"], 0.05, key="a_drop",
            help="0.5 = a buyer who hits an issue is half as likely to buy again.")
        a["orders_per_repeat_customer_per_year"] = st.number_input(
            "Orders per repeat customer per year", 0.5, 24.0, D["orders_per_repeat_customer_per_year"], 0.5,
            key="a_orders")
        st.caption("Baseline repeat rate (no issue)")
        for c in cats:
            a["baseline_repeat_rate"][c] = st.slider(
                c, 0.0, 1.0, float(D["baseline_repeat_rate"].get(c, D["baseline_repeat_rate"]["default"])), 0.01,
                key=f"a_base_{c}")

    with st.expander("Order value and margin"):
        for c in cats:
            col1, col2 = st.columns(2)
            a["average_order_value"][c] = col1.number_input(
                f"AOV · {c} (₹)", 0.0, 20000.0,
                float(D["average_order_value"].get(c, D["average_order_value"]["default"])), 50.0, key=f"a_aov_{c}")
            a["gross_margin_pct"][c] = col2.number_input(
                f"Margin · {c}", 0.0, 1.0,
                float(D["gross_margin_pct"].get(c, D["gross_margin_pct"]["default"])), 0.05, key=f"a_gm_{c}")

    with st.expander("Costs"):
        a["customer_acquisition_cost"] = st.number_input(
            "Customer acquisition cost (₹)", 0.0, 10000.0, D["customer_acquisition_cost"], 50.0, key="a_cac")
        a["refund_cost_pct"] = st.slider("Refund cost (% of AOV, avg per affected buyer)", 0.0, 1.0,
                                         D["refund_cost_pct"], 0.01, key="a_refund")
        a["reshipping_cost"] = st.number_input("Reshipping cost per affected buyer (₹)", 0.0, 2000.0,
                                               D["reshipping_cost"], 10.0, key="a_reship")
        a["review_bias_adjustment"] = st.slider(
            "Review bias adjustment", 0.05, 1.0, D["review_bias_adjustment"], 0.05, key="a_bias",
            help="Reviews over-represent unhappy buyers. Audit issue rates are multiplied by this. "
                 "Use 1.0 for test-order or internal data.")

    with st.expander("First-time buyers per month"):
        from src.model import buyers_for
        cells = rates[["product_category", "channel_type"]].drop_duplicates().sort_values(
            ["product_category", "channel_type"])
        btab = cells.assign(buyers=[buyers_for(D, c, ch) for c, ch in cells.itertuples(index=False)])
        bkey = "ed_buyers_" + hashlib.md5(btab.to_csv().encode()).hexdigest()[:8]
        edited_b = st.data_editor(btab, key=bkey, hide_index=True, disabled=["product_category", "channel_type"],
                                  column_config={
                                      "product_category": "Category", "channel_type": "Channel",
                                      "buyers": st.column_config.NumberColumn("Buyers / month", min_value=0,
                                                                              step=500, format="%d")})
        a["buyers"] = edited_b.fillna({"buyers": 0})
        a["buyers_default"] = st.number_input("Default for any other cell", 0.0, 1e7, D["buyers_default"], 500.0,
                                              key="a_buyers_default")

    with st.expander("Candidate fixes"):
        st.caption("Edit, add or delete rows. “All” targets every issue, category or channel.")
        edited_f = st.data_editor(
            D["fixes"], key="ed_fixes", hide_index=True, num_rows="dynamic",
            column_config={
                "fix_name": st.column_config.TextColumn("Fix", required=True, width="medium"),
                "issue_type": st.column_config.SelectboxColumn("Issue", options=[ALL] + ISSUE_TYPES, required=True),
                "product_category": st.column_config.SelectboxColumn("Category", options=[ALL] + cats, required=True),
                "channel_type": st.column_config.SelectboxColumn("Channel", options=[ALL] + chans, required=True),
                "fix_cost": st.column_config.NumberColumn("Cost (₹)", min_value=0, step=10000, format="%d"),
                "expected_issue_reduction_pct": st.column_config.NumberColumn(
                    "Reduction", min_value=0.0, max_value=1.0, step=0.05, format="percent"),
            })
        a["fixes"] = edited_f.dropna(subset=["fix_name", "issue_type", "product_category", "channel_type"]) \
            .fillna({"fix_cost": 0, "expected_issue_reduction_pct": 0}).reset_index(drop=True)

rank_by = "payback"
costs, ranking = run(rates, a, by=rank_by)

if synthetic:
    ui.synthetic_banner("Rupee values come from illustrative assumptions, not BSC's figures.")

FOOT = ("Results depend on the assumptions in the sidebar, all of which are illustrative and editable. "
        "Not a forecast and not BSC data.")

tabs = st.tabs(["Overview", "Cost of each drop-off", "What to fix first", "How sure are we?",
                "Before vs after", "Download"])

# ------------------------------------------------------------------ 1 Overview
with tabs[0]:
    ui.label("The business question")
    ui.lede("How can BSC turn more first-time buyers into repeat customers? "
            "This model puts a rupee value on each drop-off point and ranks what to fix first.")
    ui.body("BSC's parent company grew revenue 139% to ₹634.7 Cr in FY26 and spent ₹158 Cr on advertising. "
            "A customer who comes back on their own is one fewer customer to win through paid media, so "
            "every bad first experience has a cost beyond the refund.")
    ui.label("How it links to the audit")
    audit_link = LINKS.get("audit_app_url") or LINKS["audit_repo_url"]
    audit_text = "live audit app" if LINKS.get("audit_app_url") else "audit repo"
    ui.note(
        f"<b>1. Audit</b> (<a href='{html.escape(audit_link)}' target='_blank'>{audit_text}</a>) reads public reviews "
        "and test orders and works out how often each problem shows up, by product category and channel. "
        "It publishes <code>issue_rates.csv</code>.<br>"
        "<b>2. This model</b> reads that file, puts a rupee cost on every drop-off point and ranks candidate fixes "
        "by payback.<br>"
        "<b>3. Fix</b> the top-ranked problem.<br>"
        "<b>4. Re-audit</b>: run the audit again and compare the two files in the <i>Before vs after</i> tab to "
        "measure the value recovered.")
    st.caption(f"Input in use: {source_note} · {len(rates)} rows · "
               f"{rates[['product_category', 'channel_type']].drop_duplicates().shape[0]} category × channel cells.")
    ui.label("The four formulas, in plain English")
    ui.note(
        "<i>Affected buyers</i> = first-time buyers per month × issue rate × review bias adjustment.<br><br>"
        "<b>1. Direct cost</b> = affected buyers × (refund cost + reshipping cost). What the problem costs to "
        "put right.<br>"
        "<b>2. Lost repeat value</b> = affected buyers × baseline repeat rate × repeat-rate drop × orders per year × "
        "average order value × gross margin. The margin from customers who would have come back but now won't.<br>"
        "<b>3. Replacement acquisition cost</b> = those lost repeat customers × customer acquisition cost. "
        "What it costs to win someone new in their place.<br>"
        "<b>4. Total monthly cost</b> = 1 + 2 + 3, for each category × channel × issue.<br><br>"
        "For each fix: <b>monthly saving</b> = total cost it targets × expected reduction; "
        "<b>payback</b> = fix cost ÷ monthly saving.")

# ------------------------------------------------------------------ 2 Cost
with tabs[1]:
    total = costs["total_monthly_cost"].sum()
    by_issue = costs.groupby("issue_type")[[c for c, _, _ in COMPONENTS] + ["total_monthly_cost"]].sum() \
        .sort_values("total_monthly_cost", ascending=True)
    worst = costs.sort_values("total_monthly_cost", ascending=False).iloc[0] if len(costs) else None
    ui.label("Cost of each drop-off")
    ui.kpi_row([
        ui.kpi("Total monthly cost", inr(total), "from one month of first-time buyers", accent=True),
        ui.kpi("Annual equivalent", inr(total * a["months_per_year"])),
        ui.kpi("Repeat customers lost", f"{costs['lost_repeat_customers'].sum():,.0f}", "per month"),
        ui.kpi("Costliest drop-off",
               ISSUE_LABELS[worst["issue_type"]] if worst is not None else "–",
               f"{worst['product_category']} · {worst['channel_type']}" if worst is not None else "", small=True),
    ])
    ui.label("Monthly cost by issue")
    fig = go.Figure()
    for col, name, colour in COMPONENTS:
        fig.add_bar(y=[ISSUE_LABELS[i] for i in by_issue.index], x=by_issue[col], name=name, orientation="h",
                    marker_color=colour, marker_line=dict(color=ui.WHITE, width=1),
                    hovertemplate="%{y}<br>" + name + ": ₹%{x:,.0f}<extra></extra>")
    fig.add_scatter(y=[ISSUE_LABELS[i] for i in by_issue.index], x=by_issue["total_monthly_cost"],
                    mode="text", text=[f"  {inr(v)}" for v in by_issue["total_monthly_cost"]],
                    textposition="middle right", showlegend=False, hoverinfo="skip",
                    textfont=dict(color=ui.CHARCOAL))
    fig.update_layout(barmode="stack", height=380, legend=dict(orientation="h", y=-0.15, x=0),
                      xaxis=inr_ticks(0, by_issue["total_monthly_cost"].max() * 1.32 if len(by_issue) else 1),
                      yaxis=dict(showgrid=False))
    ui.show_chart(fig, key="cost_by_issue")

    ui.label("Where the cost sits: issue → category → channel")
    tm = costs[costs["total_monthly_cost"] > 0].copy()
    if len(tm):
        tm["issue"] = tm["issue_type"].map(ISSUE_LABELS)
        ids, labels, parents, values = [], [], [], []
        for issue, g in tm.groupby("issue"):
            ids.append(issue); labels.append(issue); parents.append(""); values.append(g["total_monthly_cost"].sum())
            for cat, g2 in g.groupby("product_category"):
                cid = f"{issue}/{cat}"
                ids.append(cid); labels.append(cat); parents.append(issue); values.append(g2["total_monthly_cost"].sum())
                for _, row in g2.iterrows():
                    ids.append(f"{cid}/{row['channel_type']}"); labels.append(row["channel_type"])
                    parents.append(cid); values.append(row["total_monthly_cost"])
        tree = go.Figure(go.Treemap(
            ids=ids, labels=labels, parents=parents, values=values, branchvalues="total",
            marker=dict(colors=values, colorscale=[[0, "#F3ECDF"], [0.5, ui.BRASS], [1, ui.TEAL]],
                        line=dict(color=ui.OFF_WHITE, width=2)),
            text=[inr(v) for v in values], texttemplate="<b>%{label}</b><br>%{text}",
            hovertemplate="%{id}<br>%{text} a month<extra></extra>",
            root_color=ui.OFF_WHITE, tiling=dict(pad=3), pathbar=dict(visible=True, thickness=22)))
        tree.update_layout(height=480, margin=dict(l=0, r=0, t=10, b=0), uniformtext=dict(minsize=11, mode="hide"))
        ui.show_chart(tree, key="treemap")
        st.caption("Box size = monthly cost. Click a box to zoom in, click the top bar to zoom out.")

    ui.label("Top drop-off points")
    top = costs.sort_values("total_monthly_cost", ascending=False).head(10)
    st.dataframe(pd.DataFrame({
        "Issue": top["issue_type"].map(ISSUE_LABELS), "Category": top["product_category"],
        "Channel": top["channel_type"], "Audit issue rate": top["issue_rate"].map(lambda v: f"{v:.0%}"),
        "Affected buyers / month": top["affected"].map(lambda v: f"{v:,.0f}"),
        "Monthly cost": top["total_monthly_cost"].map(inr),
        "Low sample": top["low_sample_flag"].map({True: "Yes", False: ""}),
    }), hide_index=True)
    ui.footer(FOOT)

# ------------------------------------------------------------------ 3 Fix first
with tabs[2]:
    ui.label("What to fix first")
    rank_by = st.radio("Rank by", ["payback", "annual_saving"], horizontal=True,
                       format_func=lambda k: "Fastest payback" if k == "payback" else "Biggest annual saving")
    _, ranking = run(rates, a, by=rank_by)
    st.markdown(f'<div class="gl-takeaway">{html.escape(takeaway(ranking))}</div>', unsafe_allow_html=True)
    if len(ranking):
        show = pd.DataFrame({
            "Rank": range(1, len(ranking) + 1),
            "Fix": ranking["fix_name"],
            "Targets": ranking.apply(target_phrase, axis=1).str.capitalize(),
            "Fix cost": ranking["fix_cost"].map(inr),
            "Annual saving": ranking["annual_saving"].map(inr),
            "Payback": ranking["payback_months"].map(months),
            "Low-sample share": ranking["low_sample_share"].map(lambda s: f"{s:.0%}" if s > 0 else "–"),
        })
        styled = show.style.apply(lambda r: [f"background-color: #EFE3CC; font-weight: 600"
                                             if r.name == 0 else "" for _ in r], axis=1)
        st.dataframe(styled, hide_index=True, column_config={
            "Rank": st.column_config.NumberColumn(width="small"),
            "Fix": st.column_config.TextColumn(width="medium"),
            "Targets": st.column_config.TextColumn(width="medium")})
        st.caption("Top row highlighted. “Low-sample share” = share of the targeted cost that comes from "
                   "category × channel cells with too few reviews to be reliable.")
        ui.label("Payback, in months")
        pb = ranking.assign(p=ranking["payback_months"].replace(math.inf, float("nan")))
        bar = go.Figure(go.Bar(
            y=pb["fix_name"], x=pb["p"], orientation="h",
            marker_color=[ui.BRASS if i == 0 else ui.TEAL for i in range(len(pb))],
            text=pb["payback_months"].map(months), textposition="outside", cliponaxis=False,
            hovertemplate="%{y}<br>Payback %{x:.1f} months<extra></extra>"))
        bar.update_layout(height=90 + 48 * len(pb), yaxis=dict(autorange="reversed", showgrid=False),
                          xaxis=dict(title="Months to pay back", range=[0, (pb["p"].max() or 1) * 1.25]))
        ui.show_chart(bar, key="payback")
    ui.footer(FOOT)

# ------------------------------------------------------------------ 4 Sensitivity
with tabs[3]:
    ui.label("How sure are we?")
    swing = float(SENS["swing"])
    base_top, sens = sensitivity(rates, a, SENS["variables"], swing, by=rank_by)
    ui.body(f"Each of the three most uncertain inputs is moved {swing:.0%} down and {swing:.0%} up, one at a "
            "time, while everything else stays the same. The chart shows how the top fix's annual saving moves.")
    if base_top is None or sens.empty:
        st.info("Add a candidate fix to run the sensitivity check.")
    else:
        changed = sens[sens["top_fix_changes"]]
        if changed.empty:
            msg = (f"<b>The top fix stays the same.</b> “{html.escape(base_top)}” remains first in all "
                   f"{len(sens) * 2} scenarios, so the recommendation does not hinge on any one of these guesses.")
        else:
            parts = []
            for _, r in changed.iterrows():
                for side, sign in (("low", "−"), ("high", "+")):
                    if r[f"top_fix_{side}"] != base_top:
                        parts.append(f"{VAR_LABELS.get(r['variable'], r['variable']).lower()} {sign}{swing:.0%} "
                                     f"(→ “{html.escape(str(r[f'top_fix_{side}']))}”)")
            msg = (f"<b>The top fix can change.</b> “{html.escape(base_top)}” is first in the base case, but not when "
                   + "; ".join(parts) + ". Firm up these inputs before committing.")
        st.markdown(f'<div class="gl-takeaway">{msg}</div>', unsafe_allow_html=True)
        base = float(sens["base_saving"].iloc[0])
        labels = [VAR_LABELS.get(v, v) for v in sens["variable"]]
        fig = go.Figure()
        fig.add_bar(y=labels, x=sens["saving_low"] - base, base=base, orientation="h", name=f"Input −{swing:.0%}",
                    marker_color=ui.TEAL, text=sens["saving_low"].map(inr), textposition="outside", cliponaxis=False,
                    hovertemplate="%{y} −" + f"{swing:.0%}" + "<br>Annual saving ₹%{customdata:,.0f}<extra></extra>",
                    customdata=sens["saving_low"])
        fig.add_bar(y=labels, x=sens["saving_high"] - base, base=base, orientation="h", name=f"Input +{swing:.0%}",
                    marker_color=ui.BRASS, text=sens["saving_high"].map(inr), textposition="outside", cliponaxis=False,
                    hovertemplate="%{y} +" + f"{swing:.0%}" + "<br>Annual saving ₹%{customdata:,.0f}<extra></extra>",
                    customdata=sens["saving_high"])
        fig.add_vline(x=base, line=dict(color=ui.CHARCOAL, width=1, dash="dot"),
                      annotation_text=f"Base {inr(base)}", annotation_position="top")
        span = max((sens[["saving_low", "saving_high"]] - base).abs().max().max(), 1)
        fig.update_layout(barmode="overlay", height=320, legend=dict(orientation="h", y=-0.2, x=0),
                          xaxis=inr_ticks(max(0, base - span * 1.6), base + span * 1.6),
                          yaxis=dict(showgrid=False), margin=dict(t=50))
        ui.show_chart(fig, key="tornado")
        st.caption(f"Tornado chart: annual saving of “{base_top}”. Longest bar = the input the answer is most "
                   "sensitive to.")
        st.dataframe(pd.DataFrame({
            "Input": labels,
            f"Top fix at −{swing:.0%}": sens["top_fix_low"], f"Top fix at +{swing:.0%}": sens["top_fix_high"],
            "Annual saving range": [f"{inr(lo)} – {inr(hi)}" for lo, hi in
                                    zip(sens[["saving_low", "saving_high"]].min(axis=1),
                                        sens[["saving_low", "saving_high"]].max(axis=1))],
        }), hide_index=True)
    ui.footer(FOOT)

# ------------------------------------------------------------------ 5 Before vs after
with tabs[4]:
    ui.label("Before vs after: closing the loop")
    ui.body("After a fix goes live, run the audit again and upload both issue_rates files here. The model "
            "prices the change using the same assumptions, so you can see the value recovered.")
    c1, c2 = st.columns(2)
    up_b = c1.file_uploader("Before (issue_rates.csv)", type="csv", key="ba_before")
    up_a = c2.file_uploader("After (issue_rates.csv)", type="csv", key="ba_after")
    try:
        before = load_upload(up_b) if up_b else rates
        after = load_upload(up_a) if up_a else load_sample(SAMPLE_AFTER)
    except Exception as e:
        st.error(f"Could not read a file: {e}")
        before, after = rates, load_sample(SAMPLE_AFTER)
    if not up_b or not up_a:
        st.caption(("Before: " + ("uploaded file" if up_b else "the current input")) + " · After: " +
                   ("uploaded file" if up_a else "SYNTHETIC example where wrong/missing items on Quick commerce "
                    "were halved"))
    ba = before_after(before, after, a)
    det = ba["detail"]
    moved = det[det["rate_change"].abs() > 1e-9]
    ui.kpi_row([
        ui.kpi("Value recovered", inr(ba["monthly_value_recovered"]), "per month", accent=True),
        ui.kpi("Annualised", inr(ba["annual_value_recovered"])),
        ui.kpi("Cells that improved", f"{int((det['rate_change'] < -1e-9).sum())}", f"of {len(det)} compared"),
        ui.kpi("Cells that got worse", f"{int((det['rate_change'] > 1e-9).sum())}"),
    ])
    if ba["unmatched_rows"]:
        st.caption(f"{ba['unmatched_rows']} row(s) appear in only one file and are left out of the comparison.")
    if len(moved):
        lab = (moved["issue_type"].map(ISSUE_LABELS) + "<br>" + moved["product_category"] + " · "
               + moved["channel_type"])
        fig = go.Figure([
            go.Bar(name="Before", y=lab, x=moved["issue_rate_before"], orientation="h", marker_color=ui.GREY,
                   marker_line=dict(color=ui.MUTED, width=1), text=moved["issue_rate_before"].map(lambda v: f"{v:.0%}"),
                   textposition="outside", cliponaxis=False),
            go.Bar(name="After", y=lab, x=moved["issue_rate_after"], orientation="h", marker_color=ui.TEAL,
                   text=moved["issue_rate_after"].map(lambda v: f"{v:.0%}"), textposition="outside", cliponaxis=False),
        ])
        fig.update_layout(barmode="group", height=140 + 70 * len(moved), xaxis=dict(tickformat=".0%"),
                          yaxis=dict(autorange="reversed", showgrid=False), legend=dict(orientation="h", y=1.1, x=0))
        ui.label("Issue rate, before and after")
        ui.show_chart(fig, key="ba_chart")
        st.dataframe(pd.DataFrame({
            "Issue": moved["issue_type"].map(ISSUE_LABELS), "Category": moved["product_category"],
            "Channel": moved["channel_type"],
            "Before": moved["issue_rate_before"].map(lambda v: f"{v:.1%}"),
            "After": moved["issue_rate_after"].map(lambda v: f"{v:.1%}"),
            "Value recovered / month": moved["value_recovered"].map(inr),
        }), hide_index=True)
    else:
        st.info("The two files have the same issue rates, so there is no change to price.")
    ui.footer(FOOT)

# ------------------------------------------------------------------ 6 Download
with tabs[5]:
    ui.label("Download the model")
    ui.body("An Excel workbook with the same logic as this app, using real formulas: change a blue input on "
            "the Assumptions sheet and the Model and Fix Ranking sheets recalculate. It uses the assumptions "
            "currently set in the sidebar.")
    xlsx = build_workbook(rates, a, meta, synthetic, a["months_per_year"])
    st.download_button("Download Excel workbook", xlsx, "bsc_repeat_value_model.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    ui.note("<b>Sheets:</b> Read Me · Assumptions (blue = inputs) · Issue Rates · Model (formulas) · "
            "Fix Ranking (formulas, top fix highlighted).")
    c1, c2 = st.columns(2)
    c1.download_button("Cost table (CSV)", costs.to_csv(index=False).encode(), "cost_table.csv", "text/csv")
    c2.download_button("Fix ranking (CSV)", ranking.to_csv(index=False).encode(), "fix_ranking.csv", "text/csv")
    ui.footer(FOOT + f" · <a href='{html.escape(LINKS['this_repo_url'])}'>Source code</a>")
