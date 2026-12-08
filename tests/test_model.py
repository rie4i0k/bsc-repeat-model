import math

import pandas as pd
import pytest

from src.data import SAMPLE_AFTER, load_sample
from src.model import (
    before_after, cost_table, inr, load_assumptions, rank_fixes, run, scale, sensitivity,
    takeaway, validate_rates,
)


def toy_assumptions(**over):
    a = {
        "average_order_value": {"Razor": 500.0, "default": 400.0},
        "gross_margin_pct": {"Razor": 0.6, "default": 0.5},
        "baseline_repeat_rate": {"Razor": 0.4, "default": 0.2},
        "review_bias_adjustment": 1.0,
        "repeat_rate_drop_if_issue": 0.5,
        "orders_per_repeat_customer_per_year": 3.0,
        "customer_acquisition_cost": 600.0,
        "refund_cost_pct": 0.1,
        "reshipping_cost": 50.0,
        "buyers_default": 100.0,
        "buyers": pd.DataFrame([{"product_category": "Razor", "channel_type": "Marketplace", "buyers": 1000}]),
        "fixes": pd.DataFrame([
            {"fix_name": "A", "issue_type": "delivery_delay", "product_category": "Razor",
             "channel_type": "Marketplace", "fix_cost": 100000, "expected_issue_reduction_pct": 0.5},
            {"fix_name": "B", "issue_type": "All", "product_category": "All", "channel_type": "All",
             "fix_cost": 1_000_000, "expected_issue_reduction_pct": 0.1},
            {"fix_name": "C", "issue_type": "pricing_or_value", "product_category": "Razor",
             "channel_type": "Marketplace", "fix_cost": 5000, "expected_issue_reduction_pct": 0.5},
        ]),
        "months_per_year": 12,
    }
    a.update(over)
    return a


RATES = validate_rates(pd.DataFrame([
    {"product_category": "Razor", "channel_type": "Marketplace", "issue_type": "delivery_delay",
     "issue_rate": 0.2, "sample_size": 25, "low_sample_flag": False},
    {"product_category": "Trimmer", "channel_type": "Own website", "issue_type": "product_quality",
     "issue_rate": 0.5, "sample_size": 4, "low_sample_flag": True},
]))


def test_four_formulas_by_hand():
    c = cost_table(RATES, toy_assumptions()).set_index("product_category")
    r = c.loc["Razor"]
    affected = 1000 * 0.2                                  # 200 buyers
    assert r["affected"] == pytest.approx(affected)
    assert r["direct_cost"] == pytest.approx(affected * (0.1 * 500 + 50))          # 20,000
    lost = affected * 0.4 * 0.5                            # 40 customers
    assert r["lost_repeat_customers"] == pytest.approx(lost)
    assert r["lost_repeat_value"] == pytest.approx(lost * 3 * 500 * 0.6)          # 36,000
    assert r["replacement_cost"] == pytest.approx(lost * 600)                     # 24,000
    assert r["total_monthly_cost"] == pytest.approx(20000 + 36000 + 24000)


def test_defaults_used_for_unlisted_category_and_cell():
    t = cost_table(RATES, toy_assumptions()).set_index("product_category").loc["Trimmer"]
    assert t["buyers"] == 100 and t["aov"] == 400 and t["baseline_repeat"] == 0.2


def test_review_bias_adjustment_scales_everything_linearly():
    full = cost_table(RATES, toy_assumptions())["total_monthly_cost"].sum()
    quarter = cost_table(RATES, toy_assumptions(review_bias_adjustment=0.25))["total_monthly_cost"].sum()
    assert quarter == pytest.approx(full * 0.25)


def test_fix_saving_payback_and_wildcards():
    a = toy_assumptions()
    costs = cost_table(RATES, a)
    rk = rank_fixes(costs, a["fixes"], by="payback").set_index("fix_name")
    assert rk.loc["A", "monthly_saving"] == pytest.approx(80000 * 0.5)
    assert rk.loc["A", "payback_months"] == pytest.approx(100000 / 40000)
    assert rk.loc["A", "annual_saving"] == pytest.approx(40000 * 12)
    assert rk.loc["B", "targeted_monthly_cost"] == pytest.approx(costs["total_monthly_cost"].sum())  # "All"
    assert math.isinf(rk.loc["C", "payback_months"])  # targets an issue with no data
    assert rk.loc["A", "payback_rank"] == 1 and rk.loc["C", "payback_rank"] == 3


def test_ranking_by_annual_saving():
    a = toy_assumptions()
    rk = rank_fixes(cost_table(RATES, a), a["fixes"], by="annual_saving")
    assert list(rk["annual_saving"]) == sorted(rk["annual_saving"], reverse=True)


def test_low_sample_share():
    a = toy_assumptions()
    rk = rank_fixes(cost_table(RATES, a), a["fixes"]).set_index("fix_name")
    assert rk.loc["A", "low_sample_share"] == 0
    assert 0 < rk.loc["B", "low_sample_share"] < 1


def test_scale_does_not_mutate_original():
    a = toy_assumptions()
    b = scale(a, "average_order_value", 1.25)
    assert b["average_order_value"]["Razor"] == 625 and a["average_order_value"]["Razor"] == 500
    assert scale(a, "customer_acquisition_cost", 0.75)["customer_acquisition_cost"] == 450


def test_sensitivity_reports_top_fix_and_range():
    top, s = sensitivity(RATES, toy_assumptions(), ["repeat_rate_drop_if_issue", "average_order_value",
                                                     "customer_acquisition_cost"])
    assert top == "A"
    assert len(s) == 3
    assert (s["saving_high"] > s["saving_low"]).all()
    assert not s["top_fix_changes"].any()


def test_before_after_value_recovered():
    a = toy_assumptions()
    after = RATES.copy()
    after.loc[0, "issue_rate"] = 0.1  # halve the Razor delivery issue
    ba = before_after(RATES, after, a)
    assert ba["monthly_value_recovered"] == pytest.approx(80000 / 2)
    assert ba["annual_value_recovered"] == pytest.approx(40000 * 12)


def test_takeaway_sentence():
    a = toy_assumptions()
    _, rk = run(RATES, a)
    s = takeaway(rk)
    assert s.startswith("Start with “A”") and "pay back" in s


def test_validate_rates_rejects_wrong_columns():
    with pytest.raises(ValueError):
        validate_rates(pd.DataFrame({"foo": [1]}))


def test_inr_format():
    assert inr(1.5e7) == "₹1.50 Cr" and inr(250000) == "₹2.5 L" and inr(999) == "₹999"


def test_real_config_and_sample_files_run():
    a = load_assumptions()
    costs, rk = run(load_sample(), a)
    assert costs["total_monthly_cost"].ge(0).all() and len(rk) == len(a["fixes"])
    ba = before_after(load_sample(), load_sample(SAMPLE_AFTER), a)
    assert ba["monthly_value_recovered"] > 0
