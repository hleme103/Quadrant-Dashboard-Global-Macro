"""CFTC Commitments of Traders (COT): who is long or short the main futures.

Source: CFTC "Traders in Financial Futures" (futures only), public Socrata API,
no key needed. Positions are as of Tuesday and published on Friday.

Two groups matter for macro:
- Leveraged funds (hedge funds, CTAs): fast, trend-following money;
- Asset managers (pension funds, mutual funds): slower, structural money.
For currency futures, long = long the foreign currency against the US dollar.
"""

from __future__ import annotations

import urllib.parse

import pandas as pd

URL = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"

CONTRACTS = {  # CFTC code -> (label, group)
    "099741": ("Euro", "FX"), "097741": ("Japanese yen", "FX"),
    "096742": ("British pound", "FX"), "092741": ("Swiss franc", "FX"),
    "090741": ("Canadian dollar", "FX"), "232741": ("Australian dollar", "FX"),
    "112741": ("New Zealand dollar", "FX"), "095741": ("Mexican peso", "FX"),
    "102741": ("Brazilian real", "FX"), "098662": ("US dollar index", "FX"),
    "042601": ("UST 2Y note", "Rates"), "044601": ("UST 5Y note", "Rates"),
    "043602": ("UST 10Y note", "Rates"), "020601": ("UST bond", "Rates"),
    "13874A": ("E-mini S&P 500", "Equities"), "209742": ("Nasdaq-100 mini", "Equities"),
}


def load(years: int = 3) -> pd.DataFrame:
    """Weekly positions for CONTRACTS over the last `years` years (one row per week and contract)."""
    since = (pd.Timestamp.today() - pd.DateOffset(years=years)).strftime("%Y-%m-%d")
    codes = ",".join(f"'{c}'" for c in CONTRACTS)
    query = {
        "$select": ("report_date_as_yyyy_mm_dd,cftc_contract_market_code,open_interest_all,"
                    "lev_money_positions_long,lev_money_positions_short,"
                    "asset_mgr_positions_long,asset_mgr_positions_short"),
        "$where": f"cftc_contract_market_code in({codes}) AND report_date_as_yyyy_mm_dd >= '{since}'",
        "$order": "report_date_as_yyyy_mm_dd",
        "$limit": "10000",
    }
    df = pd.read_json(URL + "?" + urllib.parse.urlencode(query))
    df = df.rename(columns={"report_date_as_yyyy_mm_dd": "date",
                            "cftc_contract_market_code": "code",
                            "open_interest_all": "oi"})
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    df["code"] = df["code"].astype(str).str.strip()
    df["lev_net"] = df["lev_money_positions_long"] - df["lev_money_positions_short"]
    df["am_net"] = df["asset_mgr_positions_long"] - df["asset_mgr_positions_short"]
    df["label"] = df["code"].map(lambda c: CONTRACTS.get(c, (c, ""))[0])
    df["group"] = df["code"].map(lambda c: CONTRACTS.get(c, ("", ""))[1])
    return df.sort_values(["code", "date"])


def snapshot(df: pd.DataFrame, group: str | None = None) -> pd.DataFrame:
    """Latest week per contract: net positions, % of open interest, 1-week change and
    where the leveraged-fund net position sits in its 3-year range (0 = most short ever,
    100 = most long ever)."""
    rows = []
    for code, g in df.groupby("code"):
        g = g.dropna(subset=["lev_net"])
        if g.empty or (group and CONTRACTS.get(code, ("", ""))[1] != group):
            continue
        last = g.iloc[-1]
        prev = g.iloc[-2] if len(g) > 1 else last
        lo, hi = g["lev_net"].min(), g["lev_net"].max()
        pct = 50.0 if hi == lo else (last["lev_net"] - lo) / (hi - lo) * 100
        rows.append({"code": code, "label": last["label"], "group": last["group"],
                     "date": last["date"], "lev_net": last["lev_net"],
                     "lev_pct_oi": last["lev_net"] / last["oi"] * 100 if last["oi"] else None,
                     "lev_chg": last["lev_net"] - prev["lev_net"],
                     "am_net": last["am_net"], "range_pct": pct})
    out = pd.DataFrame(rows)
    order = {c: i for i, c in enumerate(CONTRACTS)}
    return out.sort_values("code", key=lambda s: s.map(order)).reset_index(drop=True)
