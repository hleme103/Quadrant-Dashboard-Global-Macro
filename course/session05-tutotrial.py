from pathlib import Path

import pandas as pd

# the course file lives in data/ at the project root
CSV = Path(__file__).resolve().parent.parent / "data" / "es_zn_closes.csv"

prices = pd.read_csv(CSV, parse_dates=["Date"], index_col="Date")
print()
print(prices.isna().sum())
print()
