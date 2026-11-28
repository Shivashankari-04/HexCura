"""Download the UCI Diabetes 130-US Hospitals dataset (synthetic fallback if offline)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml import data  # noqa: E402
from ml.config import RAW_CSV  # noqa: E402

if __name__ == "__main__":
    if RAW_CSV.exists():
        print(f"Already present: {RAW_CSV}")
    else:
        df = data.load_raw()
        print(f"Ready: {RAW_CSV} ({len(df)} rows)")
