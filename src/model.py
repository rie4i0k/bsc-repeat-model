"""The repeat-customer value model.

For each product category x channel x issue (one row of issue_rates.csv):

  rate used                = audit issue rate x review-bias adjustment
  affected buyers          = monthly first-time buyers x rate used
  1. direct cost           = affected x (refund cost % x AOV + reshipping cost)
  2. lost repeat value     = lost repeat customers x orders per year x AOV x gross margin
       where lost repeat customers = affected x baseline repeat rate x repeat-rate drop
  3. replacement cost      = lost repeat customers x customer acquisition cost (CAC)
  4. total monthly cost    = 1 + 2 + 3

"Monthly" means: the cost created by one month's first-time buyers. Lost repeat
value counts the margin those lost customers would have brought over the next year.

Per candidate fix:
  monthly saving = total cost of the rows it targets x expected issue reduction
  payback months = fix cost / monthly saving
  annual saving  = monthly saving x 12

Every number comes from the assumptions dict (see config/assumptions.yaml).
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
ASSUMPTIONS_PATH = ROOT / "config" / "assumptions.yaml"
SETTINGS_PATH = ROOT / "config" / "settings.yaml"

ALL = "All"
ISSUE_TYPES = [
    "delivery_delay", "wrong_or_missing_item", "product_quality",
    "warranty_or_support", "refund_or_return", "pricing_or_value",
]
ISSUE_LABELS = {
    "delivery_delay": "Delivery delay",
    "wrong_or_missing_item": "Wrong or missing item",
    "product_quality": "Product quality",
    "warranty_or_support": "Warranty or support",
    "refund_or_return": "Refund or return",
    "pricing_or_value": "Pricing or value",
}
RATE_COLUMNS = ["product_category", "channel_type", "issue_type", "issue_rate", "sample_size", "low_sample_flag"]
FIX_COLUMNS = ["fix_name", "issue_type", "product_category", "channel_type", "fix_cost", "expected_issue_reduction_pct"]
PER_CATEGORY = ["average_order_value", "gross_margin_pct", "baseline_repeat_rate"]
SCALARS = ["review_bias_adjustment", "repeat_rate_drop_if_issue", "orders_per_repeat_customer_per_year", "customer_acquisition_cost",
           "refund_cost_pct", "reshipping_cost"]


# ------------------------------------------------------------------ assumptions

def load_yaml(path: Path | str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_assumptions(path: Path | str = ASSUMPTIONS_PATH) -> dict:
    """Flatten assumptions.yaml into the plain dict the model uses."""
    cfg = load_yaml(path)
    a: dict = {k: dict(cfg[k]["values"]) for k in PER_CATEGORY}
    for k in SCALARS:
        a[k] = float(cfg[k]["value"])
    buyers = cfg["monthly_first_time_buyers"]
    a["buyers_default"] = float(buyers["default"])
    a["buyers"] = pd.DataFrame(buyers["values"], columns=["product_category", "channel_type", "buyers"])
    a["fixes"] = pd.DataFrame(cfg["fixes"]["items"], columns=FIX_COLUMNS)
    a["months_per_year"] = int(load_yaml(SETTINGS_PATH).get("months_per_year", 12))
    return a


def assumption_meta(path: Path | str = ASSUMPTIONS_PATH) -> dict:
    """Descriptions, units and sources for display and the Excel Read Me."""
    cfg = load_yaml(path)
    return {k: {"description": v.get("description", ""), "unit": v.get("unit", ""), "source": v.get("source", "")}
            for k, v in cfg.items() if isinstance(v, dict)}


def per_cat(a: dict, key: str, category: str) -> float:
    d = a[key]
    return float(d.get(category, d["default"]))


def buyers_for(a: dict, category: str, channel: str) -> float:
    b = a["buyers"]
    hit = b[(b["product_category"] == category) & (b["channel_type"] == channel)]
    return float(hit["buyers"].iloc[0]) if len(hit) else a["buyers_default"]


def scale(a: dict, key: str, factor: float) -> dict:
    """Copy of the assumptions with one input multiplied by `factor` (used for sensitivity)."""
    b = copy.deepcopy(a)
    if key in PER_CATEGORY:
        b[key] = {k: v * factor for k, v in b[key].items()}
    else:
        b[key] = b[key] * factor
    return b


# ------------------------------------------------------------------ issue rates

def validate_rates(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in RATE_COLUMNS[:4] if c not in df.columns]
    if missing:
        raise ValueError(f"issue_rates file is missing columns: {', '.join(missing)}")
    out = df.copy()
    out["issue_rate"] = pd.to_numeric(out["issue_rate"], errors="coerce").fillna(0.0).clip(0, 1)
    if "sample_size" not in out:
        out["sample_size"] = pd.NA
    if "low_sample_flag" not in out:
        out["low_sample_flag"] = False
    out["low_sample_flag"] = out["low_sample_flag"].astype(str).str.lower().isin(["true", "1", "yes"])
    for c in ["product_category", "channel_type", "issue_type"]:
        out[c] = out[c].astype(str).str.strip()
    return out[RATE_COLUMNS].reset_index(drop=True)


# ------------------------------------------------------------------ the model

def cost_table(rates: pd.DataFrame, a: dict) -> pd.DataFrame:
    """One row per category x channel x issue with every intermediate step."""
    r = rates.copy()
    r["buyers"] = [buyers_for(a, c, ch) for c, ch in zip(r["product_category"], r["channel_type"])]
    r["aov"] = r["product_category"].map(lambda c: per_cat(a, "average_order_value", c))
    r["gross_margin"] = r["product_category"].map(lambda c: per_cat(a, "gross_margin_pct", c))
    r["baseline_repeat"] = r["product_category"].map(lambda c: per_cat(a, "baseline_repeat_rate", c))
    r["rate_used"] = r["issue_rate"] * a["review_bias_adjustment"]
    r["affected"] = r["buyers"] * r["rate_used"]
    r["direct_cost"] = r["affected"] * (a["refund_cost_pct"] * r["aov"] + a["reshipping_cost"])
    r["lost_repeat_customers"] = r["affected"] * r["baseline_repeat"] * a["repeat_rate_drop_if_issue"]
    r["lost_repeat_value"] = (r["lost_repeat_customers"] * a["orders_per_repeat_customer_per_year"]
                              * r["aov"] * r["gross_margin"])
    r["replacement_cost"] = r["lost_repeat_customers"] * a["customer_acquisition_cost"]
    r["total_monthly_cost"] = r["direct_cost"] + r["lost_repeat_value"] + r["replacement_cost"]
    return r


def _matches(series: pd.Series, target: str) -> pd.Series:
    return pd.Series(True, index=series.index) if str(target) == ALL else (series == target)


def _target_mask(costs: pd.DataFrame, fix: dict | pd.Series) -> pd.Series:
    return (_matches(costs["issue_type"], fix["issue_type"])
            & _matches(costs["product_category"], fix["product_category"])
            & _matches(costs["channel_type"], fix["channel_type"]))


def targeted_cost(costs: pd.DataFrame, fix: dict | pd.Series) -> float:
    return float(costs.loc[_target_mask(costs, fix), "total_monthly_cost"].sum())


def low_sample_share(costs: pd.DataFrame, fix: dict | pd.Series) -> float:
    """Share of the fix's targeted cost that comes from low-sample cells."""
    t = costs.loc[_target_mask(costs, fix)]
    total = t["total_monthly_cost"].sum()
    return float(t.loc[t["low_sample_flag"], "total_monthly_cost"].sum() / total) if total > 0 else 0.0


def rank_fixes(costs: pd.DataFrame, fixes: pd.DataFrame, by: str = "payback", months_per_year: int = 12) -> pd.DataFrame:
    """Monthly saving, annual saving and payback for each fix, ranked.

    by="payback": shortest payback first (ties broken by larger annual saving).
    by="annual_saving": largest annual saving first.
    """
    rows = []
    for _, f in fixes.dropna(subset=["fix_name"]).iterrows():
        tc = targeted_cost(costs, f)
        saving = tc * float(f["expected_issue_reduction_pct"])
        cost = float(f["fix_cost"])
        payback = cost / saving if saving > 0 else math.inf
        rows.append({**{k: f[k] for k in FIX_COLUMNS}, "targeted_monthly_cost": tc, "monthly_saving": saving,
                     "annual_saving": saving * months_per_year, "payback_months": payback,
                     "low_sample_share": low_sample_share(costs, f)})
    out = pd.DataFrame(rows, columns=FIX_COLUMNS + ["targeted_monthly_cost", "monthly_saving",
                                                     "annual_saving", "payback_months", "low_sample_share"])
    if out.empty:
        out["payback_rank"] = []
        out["saving_rank"] = []
        return out
    order = out.sort_values(["payback_months", "annual_saving", "fix_name"], ascending=[True, False, True]).index
    out.loc[order, "payback_rank"] = range(1, len(out) + 1)
    order = out.sort_values(["annual_saving", "fix_name"], ascending=[False, True]).index
    out.loc[order, "saving_rank"] = range(1, len(out) + 1)
    out[["payback_rank", "saving_rank"]] = out[["payback_rank", "saving_rank"]].astype(int)
    key = "payback_rank" if by == "payback" else "saving_rank"
    return out.sort_values([key, "fix_name"]).reset_index(drop=True)


def top_fix(ranking: pd.DataFrame) -> str | None:
    return None if ranking.empty else str(ranking.iloc[0]["fix_name"])


def run(rates: pd.DataFrame, a: dict, by: str = "payback") -> tuple[pd.DataFrame, pd.DataFrame]:
    costs = cost_table(rates, a)
    return costs, rank_fixes(costs, a["fixes"], by=by, months_per_year=a["months_per_year"])


# ------------------------------------------------------------------ sensitivity

def sensitivity(rates: pd.DataFrame, a: dict, variables: list[str], swing: float = 0.25,
                by: str = "payback") -> tuple[str | None, pd.DataFrame]:
    """Move each variable down and up by `swing` and record the top fix and its annual saving."""
    _, base_rank = run(rates, a, by)
    base_top = top_fix(base_rank)
    rows = []
    for var in variables:
        rec = {"variable": var}
        for side, factor in (("low", 1 - swing), ("high", 1 + swing)):
            _, rk = run(rates, scale(a, var, factor), by)
            rec[f"top_fix_{side}"] = top_fix(rk)
            hit = rk[rk["fix_name"] == base_top]
            rec[f"saving_{side}"] = float(hit["annual_saving"].iloc[0]) if len(hit) else 0.0
        rows.append(rec)
    out = pd.DataFrame(rows)
    if not out.empty:
        out["base_saving"] = float(base_rank.iloc[0]["annual_saving"]) if len(base_rank) else 0.0
        out["top_fix_changes"] = (out["top_fix_low"] != base_top) | (out["top_fix_high"] != base_top)
        out["range"] = (out["saving_high"] - out["saving_low"]).abs()
        out = out.sort_values("range", ascending=True).reset_index(drop=True)
    return base_top, out


# ------------------------------------------------------------------ before vs after

def before_after(before: pd.DataFrame, after: pd.DataFrame, a: dict) -> dict:
    """Compare two audits. Only cells measured in both files are compared."""
    keys = ["product_category", "channel_type", "issue_type"]
    cb, ca = cost_table(before, a), cost_table(after, a)
    m = cb[keys + ["issue_rate", "total_monthly_cost"]].merge(
        ca[keys + ["issue_rate", "total_monthly_cost"]], on=keys, suffixes=("_before", "_after"), how="inner")
    m["rate_change"] = m["issue_rate_after"] - m["issue_rate_before"]
    m["value_recovered"] = m["total_monthly_cost_before"] - m["total_monthly_cost_after"]
    only_before = len(cb.merge(ca[keys], on=keys, how="left", indicator=True).query("_merge == 'left_only'"))
    only_after = len(ca.merge(cb[keys], on=keys, how="left", indicator=True).query("_merge == 'left_only'"))
    return {
        "detail": m,
        "monthly_value_recovered": float(m["value_recovered"].sum()),
        "annual_value_recovered": float(m["value_recovered"].sum()) * a["months_per_year"],
        "unmatched_rows": only_before + only_after,
    }


# ------------------------------------------------------------------ words

def inr(x: float) -> str:
    """Indian-style short rupee format: ₹4.2 L, ₹1.3 Cr."""
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "–"
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x >= 1e7:
        return f"{sign}₹{x / 1e7:.2f} Cr"
    if x >= 1e5:
        return f"{sign}₹{x / 1e5:.1f} L"
    if x >= 1e3:
        return f"{sign}₹{x / 1e3:.1f} K"
    return f"{sign}₹{x:,.0f}"


def months(x: float) -> str:
    if x is None or math.isinf(x) or math.isnan(x):
        return "No saving"
    if x < 1:
        return f"{x * 30:.0f} days"
    return f"{x:.1f} months"


def target_phrase(f: dict | pd.Series) -> str:
    issue = "all issues" if f["issue_type"] == ALL else ISSUE_LABELS.get(f["issue_type"], f["issue_type"]).lower()
    cat = "" if f["product_category"] == ALL else f" for {f['product_category']}"
    chan = "" if f["channel_type"] == ALL else f" on {f['channel_type']}"
    return f"{issue}{cat}{chan}"


def takeaway(ranking: pd.DataFrame) -> str:
    if ranking.empty:
        return "Add at least one candidate fix to see a recommendation."
    t = ranking.iloc[0]
    if math.isinf(t["payback_months"]):
        return "None of the candidate fixes targets an issue that shows up in the data, so none pays back yet."
    return (f"Start with “{t['fix_name']}”: by cutting {target_phrase(t)} by "
            f"{t['expected_issue_reduction_pct']:.0%}, it should save about {inr(t['annual_saving'])} a year "
            f"and pay back its {inr(t['fix_cost'])} cost in {months(t['payback_months'])}."
            + (" Caution: most of that value comes from low-sample cells, so collect more data before acting."
               if t.get("low_sample_share", 0) > 0.5 else ""))
