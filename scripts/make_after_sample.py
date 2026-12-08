"""Create a SYNTHETIC "after the fix" issue_rates file for the Before vs after demo.

It copies the bundled sample and halves the wrong-or-missing-item rate on
Quick commerce, as if the pick-and-pack check had been rolled out and the
audit re-run. Invented data, for demonstration only.

    python scripts/make_after_sample.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
src = ROOT / "data" / "sample" / "issue_rates_SYNTHETIC_SAMPLE.csv"
dst = ROOT / "data" / "sample" / "issue_rates_after_fix_SYNTHETIC_SAMPLE.csv"

df = pd.read_csv(src)
m = (df["channel_type"] == "Quick commerce") & (df["issue_type"] == "wrong_or_missing_item")
df.loc[m, "issue_rate"] = (df.loc[m, "issue_rate"] * 0.5).round(4)
df.to_csv(dst, index=False)
print(f"Wrote {dst.name}: {int(m.sum())} rows changed")
