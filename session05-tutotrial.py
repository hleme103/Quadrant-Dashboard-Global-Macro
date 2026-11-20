import pandas as pd

prices = pd.read_csv("es_zn_closes.csv", parse_dates=["Date"], index_col="Date")
print()
print(prices.isna().sum())
print()