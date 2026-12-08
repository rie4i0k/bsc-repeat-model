"""Save the Excel version of the model (default assumptions, bundled synthetic sample) into excel/.

    python scripts/build_excel.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.data import load_sample  # noqa: E402
from src.excel import build_workbook  # noqa: E402
from src.model import load_assumptions  # noqa: E402

out = ROOT / "excel" / "BSC_Repeat_Customer_Value_Model_SYNTHETIC_SAMPLE.xlsx"
out.parent.mkdir(exist_ok=True)
a = load_assumptions()
out.write_bytes(build_workbook(load_sample(), a, {"data_source": "synthetic_sample", "generated_at": "bundled sample"},
                               synthetic=True, months_per_year=a["months_per_year"]))
print(f"Wrote {out.relative_to(ROOT)}")
