"""Cross-asset universe, performance table, personal watchlist and in-app alerts.

Prices: Yahoo Finance via yfinance. US Treasury yields: FRED (official daily
Treasury constant-maturity rates, one-day lag). Yields are shown in % and
their changes in basis points; everything else as % price changes.

The watchlist and the alert rules are saved in watchlist.json and alerts.json
at the project root, so they survive restarts.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent  # project root
WATCHLIST_FILE = ROOT / "config" / "watchlist.json"
ALERTS_FILE = ROOT / "config" / "alerts.json"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={ids}"

# ticker -> (name, group). "FRED:" tickers are yields from FRED.
UNIVERSE = {
    # Equities
    "^GSPC": ("S&P 500", "Equities"),
    "^NDX": ("Nasdaq 100", "Equities"),
    "^STOXX50E": ("Euro Stoxx 50", "Equities"),
    "^FCHI": ("CAC 40", "Equities"),
    "^GDAXI": ("DAX", "Equities"),
    "^FTSE": ("FTSE 100", "Equities"),
    "^N225": ("Nikkei 225", "Equities"),
    "EEM": ("MSCI Emerging (EEM)", "Equities"),
    "^VIX": ("VIX (S&P 500 implied vol)", "Equities"),
    # Rates
    "FRED:DGS2": ("US 2Y yield", "Rates"),
    "FRED:DGS10": ("US 10Y yield", "Rates"),
    "FRED:DGS30": ("US 30Y yield", "Rates"),
    "FRED:2s10s": ("US 2s10s curve", "Rates"),
    # FX
    "DX-Y.NYB": ("Dollar index (DXY)", "FX"),
    "EURUSD=X": ("EUR/USD", "FX"),
    "JPY=X": ("USD/JPY", "FX"),
    "GBPUSD=X": ("GBP/USD", "FX"),
    "CNY=X": ("USD/CNY", "FX"),
    "CHF=X": ("USD/CHF", "FX"),
    # Commodities & crypto
    "GC=F": ("Gold", "Commodities & crypto"),
    "SI=F": ("Silver", "Commodities & crypto"),
    "HG=F": ("Copper", "Commodities & crypto"),
    "CL=F": ("WTI crude", "Commodities & crypto"),
    "BZ=F": ("Brent crude", "Commodities & crypto"),
    "NG=F": ("Natural gas", "Commodities & crypto"),
    "BTC-USD": ("Bitcoin", "Commodities & crypto"),
    "ETH-USD": ("Ethereum", "Commodities & crypto"),
}
GROUPS = ["Equities", "Rates", "FX", "Commodities & crypto"]
DEFAULT_WATCHLIST = ["^GSPC", "^NDX", "^STOXX50E", "FRED:DGS10", "FRED:2s10s", "DX-Y.NYB",
                     "EURUSD=X", "GC=F", "CL=F", "BTC-USD"]

# 1D = previous close; the others are calendar offsets (crypto trades 7 days a week)
HORIZONS = {"1W": pd.DateOffset(weeks=1), "1M": pd.DateOffset(months=1),
            "3M": pd.DateOffset(months=3)}


def is_yield(ticker: str) -> bool:
    return ticker.startswith("FRED:")


def name_of(ticker: str) -> str:
    return UNIVERSE.get(ticker, (ticker, ""))[0]


def group_of(ticker: str) -> str:
    return UNIVERSE.get(ticker, ("", "Watchlist"))[1]


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
def _fred_yields(tickers: list[str]) -> pd.DataFrame:
    wanted = {t for t in tickers if is_yield(t)}
    if not wanted:
        return pd.DataFrame()
    ids = ["DGS2", "DGS10", "DGS30"]
    df = pd.read_csv(FRED_URL.format(ids=",".join(ids)), parse_dates=["observation_date"],
                     index_col="observation_date", na_values=".")
    df = df.loc[df.index >= pd.Timestamp.today() - pd.DateOffset(years=2)].dropna(how="all")
    df.columns = [f"FRED:{c}" for c in df.columns]
    df["FRED:2s10s"] = df["FRED:DGS10"] - df["FRED:DGS2"]
    return df[[c for c in df.columns if c in wanted]]


def load_closes(tickers: list[str]) -> pd.DataFrame:
    """Two years of daily closes for Yahoo tickers and FRED yields, one column each."""
    yahoo = [t for t in tickers if not is_yield(t)]
    frames = []
    if yahoo:
        raw = yf.download(yahoo, period="2y", auto_adjust=True, progress=False)["Close"]
        if isinstance(raw, pd.Series):
            raw = raw.to_frame(yahoo[0])
        frames.append(raw)
    frames.append(_fred_yields(tickers))
    closes = pd.concat([f for f in frames if not f.empty], axis=1).sort_index()
    closes.index = pd.to_datetime(closes.index).tz_localize(None)
    return closes.rename_axis(columns=None)


def performance(closes: pd.DataFrame) -> pd.DataFrame:
    """Last value and changes over 1D/1W/1M/3M/YTD/1Y (bp for yields, % otherwise)."""
    rows = []
    for t in closes.columns:
        s = closes[t].dropna()
        if len(s) < 2:
            continue
        last = s.iloc[-1]

        def change(past: float) -> float:
            return (last - past) * 100 if is_yield(t) else last / past - 1

        row = {"ticker": t, "name": name_of(t), "group": group_of(t), "last": last,
               "date": s.index[-1], "unit": "bp" if is_yield(t) else "%"}
        def since(date: pd.Timestamp) -> float:
            past = s.loc[:date]
            return change(past.iloc[-1]) if not past.empty else np.nan

        row["1D"] = change(s.iloc[-2])
        for label, offset in HORIZONS.items():
            row[label] = since(s.index[-1] - offset)
        row["YTD"] = since(pd.Timestamp(s.index[-1].year - 1, 12, 31))
        row["1Y"] = since(s.index[-1] - pd.DateOffset(years=1))
        row["trend"] = s.loc[s.index[-1] - pd.DateOffset(months=3):].round(4).tolist()
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Watchlist
# --------------------------------------------------------------------------
def load_watchlist() -> list[str]:
    try:
        return json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return list(DEFAULT_WATCHLIST)


def save_watchlist(tickers: list[str]) -> None:
    WATCHLIST_FILE.write_text(json.dumps(tickers, indent=2), encoding="utf-8")


def ticker_exists(ticker: str) -> bool:
    """True if Yahoo Finance returns prices for this ticker."""
    try:
        data = yf.download(ticker, period="5d", progress=False, auto_adjust=True)
        return not data.empty
    except Exception:
        return False


# --------------------------------------------------------------------------
# Alerts
# --------------------------------------------------------------------------
# A rule: {"ticker": "^GSPC", "kind": "above" | "below" | "move", "value": 7000.0}
# "move" = absolute 1-day change >= value (% for prices, bp for yields).
def load_alerts() -> list[dict]:
    try:
        return json.loads(ALERTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_alerts(rules: list[dict]) -> None:
    ALERTS_FILE.write_text(json.dumps(rules, indent=2), encoding="utf-8")


def check_alerts(rules: list[dict], perf: pd.DataFrame) -> list[str]:
    """Messages for every rule that is triggered on the latest data."""
    messages = []
    by_ticker = perf.set_index("ticker")
    for rule in rules:
        t, kind, value = rule["ticker"], rule["kind"], float(rule["value"])
        if t not in by_ticker.index:
            continue
        row = by_ticker.loc[t]
        last, unit = row["last"], row["unit"]
        if kind == "above" and last >= value:
            messages.append(f"{row['name']} is above {value:,.2f} (now {last:,.2f})")
        elif kind == "below" and last <= value:
            messages.append(f"{row['name']} is below {value:,.2f} (now {last:,.2f})")
        elif kind == "move" and pd.notna(row["1D"]):
            move = row["1D"] if unit == "bp" else row["1D"] * 100
            if abs(move) >= value:
                messages.append(f"{row['name']} moved {move:+.2f} {unit} on the day "
                                f"(threshold {value:g} {unit})")
    return messages


def regime_change(boxes: pd.Series, days: int = 7) -> str | None:
    """Message if the Map B regime changed within the last `days` calendar days."""
    labeled = boxes.dropna()
    if labeled.empty:
        return None
    changes = labeled[labeled.ne(labeled.shift())].iloc[1:]
    if changes.empty:
        return None
    when = changes.index[-1]
    if when >= labeled.index[-1] - pd.Timedelta(days=days):
        before = labeled.loc[:when].iloc[-2]
        return f"Map B regime changed on {when:%Y-%m-%d}: {before} -> {changes.iloc[-1]}"
    return None
