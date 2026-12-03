"""Rates data: US Treasury curve, slopes, real rates and breakevens, central banks.

Everything comes from FRED (Federal Reserve Bank of St. Louis):
- US Treasury constant-maturity yields (daily, one-day lag);
- 5Y/10Y TIPS real yields and breakeven inflation (daily);
- policy rates: Fed target range and ECB deposit rate (official, daily), SONIA for
  the UK (daily, tracks Bank Rate); other countries use the OECD overnight
  ("call money") rate, a close monthly proxy of the policy rate.
"""

from __future__ import annotations

import time

import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"

US_CURVE = {  # tenor label -> (FRED id, maturity in years)
    "1M": ("DGS1MO", 1 / 12), "3M": ("DGS3MO", 0.25), "6M": ("DGS6MO", 0.5),
    "1Y": ("DGS1", 1), "2Y": ("DGS2", 2), "3Y": ("DGS3", 3), "5Y": ("DGS5", 5),
    "7Y": ("DGS7", 7), "10Y": ("DGS10", 10), "20Y": ("DGS20", 20), "30Y": ("DGS30", 30),
}
INFLATION = {"DFII5": "5Y real yield (TIPS)", "DFII10": "10Y real yield (TIPS)",
             "T5YIE": "5Y breakeven inflation", "T10YIE": "10Y breakeven inflation"}

# bank -> (currency, FRED id, how to read it)
CENTRAL_BANKS = {
    "Federal Reserve": ("USD", "DFEDTARU", "official target (upper bound), daily"),
    "ECB": ("EUR", "ECBDFR", "official deposit rate, daily"),
    "Bank of England": ("GBP", "IUDSOIA", "SONIA overnight rate, daily"),
    "Bank of Japan": ("JPY", "IRSTCI01JPM156N", "overnight rate (OECD), monthly"),
    "Swiss National Bank": ("CHF", "IRSTCI01CHM156N", "overnight rate (OECD), monthly"),
    "Bank of Canada": ("CAD", "IRSTCI01CAM156N", "overnight rate (OECD), monthly"),
    "Reserve Bank of Australia": ("AUD", "IRSTCI01AUM156N", "overnight rate (OECD), monthly"),
    "Reserve Bank of NZ": ("NZD", "IR3TIB01NZM156N", "3-month rate (OECD), monthly"),
    "Riksbank": ("SEK", "IR3TIB01SEM156N", "3-month rate (OECD), monthly"),
    "Norges Bank": ("NOK", "IRSTCI01NOM156N", "overnight rate (OECD), monthly"),
    "People's Bank of China": ("CNY", "IR3TIB01CNM156N", "3-month rate (OECD), monthly"),
    "Banxico": ("MXN", "IRSTCI01MXM156N", "overnight rate (OECD), monthly"),
    "Banco Central do Brasil": ("BRL", "IRSTCI01BRM156N", "overnight rate (OECD), monthly"),
    "Reserve Bank of India": ("INR", "IRSTCI01INM156N", "overnight rate (OECD), monthly"),
    "Bank of Korea": ("KRW", "IRSTCI01KRM156N", "overnight rate (OECD), monthly"),
    "SA Reserve Bank": ("ZAR", "IRSTCI01ZAM156N", "overnight rate (OECD), monthly"),
    "Central Bank of Turkey": ("TRY", "IRSTCI01TRM156N", "overnight rate (OECD), monthly"),
}


def load_fred(ids: list[str], years: int = 6) -> pd.DataFrame:
    """One column per FRED id (one request each: FRED zips long multi-series requests)."""
    start = pd.Timestamp.today() - pd.DateOffset(years=years)
    columns = {}
    for sid in dict.fromkeys(ids):
        try:
            s = pd.read_csv(FRED_URL.format(sid=sid), parse_dates=["observation_date"],
                            index_col="observation_date", na_values=".")[sid]
        except Exception:
            continue
        columns[sid] = s.loc[s.index >= start]
        time.sleep(0.25)
    return pd.DataFrame(columns).sort_index()


def all_ids() -> list[str]:
    return ([sid for sid, _ in US_CURVE.values()] + list(INFLATION) + ["CPIAUCNS", "DFEDTARL"]
            + [cb[1] for cb in CENTRAL_BANKS.values()])


def curve_on(data: pd.DataFrame, date: pd.Timestamp) -> pd.Series:
    """US curve (tenor -> yield) on the last date at or before `date`."""
    cols = [sid for sid, _ in US_CURVE.values()]
    snap = data[cols].loc[:date].ffill().iloc[-1]
    return pd.Series({t: snap[sid] for t, (sid, _) in US_CURVE.items()})


def slopes(data: pd.DataFrame) -> pd.DataFrame:
    """2s10s and 3m10y in basis points."""
    d = data[["DGS3MO", "DGS2", "DGS10"]].dropna()
    return pd.DataFrame({"2s10s": (d["DGS10"] - d["DGS2"]) * 100,
                         "3m10y": (d["DGS10"] - d["DGS3MO"]) * 100})


def us_cpi_yoy(data: pd.DataFrame) -> pd.Series:
    cpi = data["CPIAUCNS"].dropna()
    return ((cpi / cpi.shift(12, freq="MS").reindex(cpi.index) - 1) * 100).dropna()


def central_bank_table(data: pd.DataFrame) -> pd.DataFrame:
    """Current rate and last move for each bank."""
    rows = []
    for bank, (ccy, sid, how) in CENTRAL_BANKS.items():
        if sid not in data.columns:
            continue
        s = data[sid].dropna()
        if s.empty:
            continue
        row = {"bank": bank, "ccy": ccy, "rate": s.iloc[-1], "as_of": s.index[-1],
               "source": how, "last_move_bp": None, "last_move_date": None}
        if "daily" in how and "SONIA" not in how:
            # official step series: find the last change
            moves = s[s.diff().fillna(0) != 0]
            if not moves.empty:
                row["last_move_date"] = moves.index[-1]
                row["last_move_bp"] = (moves.iloc[-1] - s.loc[:moves.index[-1]].iloc[-2]) * 100
        else:
            prev = s.loc[: s.index[-1] - pd.DateOffset(months=3)]
            if not prev.empty:
                row["last_move_bp"] = (s.iloc[-1] - prev.iloc[-1]) * 100  # 3-month change
        rows.append(row)
    return pd.DataFrame(rows)


def policy_rate(table: pd.DataFrame, ccy: str) -> tuple[float | None, str]:
    row = table[table["ccy"] == ccy]
    if row.empty:
        return None, ""
    return float(row["rate"].iloc[0]), str(row["bank"].iloc[0])
