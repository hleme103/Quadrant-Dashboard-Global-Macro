"""Macro indicators from FRED: policy path priced, credit spreads, inflation
expectations, real yield curve, yield-curve regime and a US economy scorecard."""

from __future__ import annotations

import numpy as np
import pandas as pd

from quadrant import rates as rt

IDS = [
    "DFF", "DFEDTARL", "DFEDTARU", "DGS1", "DGS2", "DGS10",      # policy path, curve
    "BAMLC0A0CM", "BAMLH0A0HYM2",                                  # credit spreads (OAS, %)
    "T5YIFR", "T10YIE", "DFII5", "DFII7", "DFII10", "DFII20", "DFII30",  # inflation, real curve
    "PAYEMS", "UNRATE", "ICSA", "PCEPILFE", "RSAFS", "INDPRO",     # economy
]
REAL_CURVE = {"5Y": ("DFII5", 5), "7Y": ("DFII7", 7), "10Y": ("DFII10", 10),
              "20Y": ("DFII20", 20), "30Y": ("DFII30", 30)}


def load(years: int = 6) -> pd.DataFrame:
    return rt.load_fred(IDS, years=years)


# --------------------------------------------------------------------------
# 1. Policy path priced
# --------------------------------------------------------------------------
def moves_priced(data: pd.DataFrame) -> pd.DataFrame:
    """Rough number of 25 bp Fed moves priced: (Treasury yield - Fed target midpoint) / 0.25.
    Negative = cuts. 1Y yield ~ next 12 months, 2Y ~ next 2 years (term premium ignored)."""
    d = data[["DFEDTARL", "DFEDTARU", "DGS1", "DGS2"]].ffill().dropna()
    mid = (d["DFEDTARL"] + d["DFEDTARU"]) / 2
    return pd.DataFrame({"mid": mid,
                         "12 months": (d["DGS1"] - mid) / 0.25,
                         "2 years": (d["DGS2"] - mid) / 0.25})


# --------------------------------------------------------------------------
# 5. Real yield curve
# --------------------------------------------------------------------------
def real_curve_on(data: pd.DataFrame, date: pd.Timestamp) -> pd.Series:
    snap = data[[sid for sid, _ in REAL_CURVE.values()]].loc[:date].ffill().iloc[-1]
    return pd.Series({t: snap[sid] for t, (sid, _) in REAL_CURVE.items()})


# --------------------------------------------------------------------------
# 8. Yield-curve regime (bull/bear, steepener/flattener)
# --------------------------------------------------------------------------
CURVE_REGIMES = {
    "Bull steepener": "yields down, short end falls more (often: cuts being priced)",
    "Bull flattener": "yields down, long end falls more (often: growth worries, flight to safety)",
    "Bear steepener": "yields up, long end rises more (often: term premium, supply, inflation risk)",
    "Bear flattener": "yields up, short end rises more (often: hikes being priced)",
}


def classify(d2: float, d10: float) -> str:
    """d2, d10 = changes in the 2Y and 10Y yields over the same window."""
    level, slope = (d2 + d10) / 2, d10 - d2
    return f"{'Bull' if level < 0 else 'Bear'} {'steepener' if slope > 0 else 'flattener'}"


def curve_moves(data: pd.DataFrame, days: int) -> dict:
    """Change in 2Y and 10Y (bp) over the last `days` trading days and its label."""
    d = data[["DGS2", "DGS10"]].dropna()
    d2 = (d["DGS2"].iloc[-1] - d["DGS2"].iloc[-1 - days]) * 100
    d10 = (d["DGS10"].iloc[-1] - d["DGS10"].iloc[-1 - days]) * 100
    return {"d2": d2, "d10": d10, "slope": d10 - d2, "label": classify(d2, d10)}


def curve_regime_history(data: pd.DataFrame, days: int = 21) -> pd.Series:
    """Label of each day from the move over the previous `days` trading days."""
    d = data[["DGS2", "DGS10"]].dropna()
    c2, c10 = d["DGS2"].diff(days), d["DGS10"].diff(days)
    out = pd.Series([classify(a, b) for a, b in zip(c2, c10)], index=d.index)
    return out[c2.notna()]


# --------------------------------------------------------------------------
# 9. US economy scorecard
# --------------------------------------------------------------------------
def scorecard(data: pd.DataFrame) -> list[dict]:
    """Latest US data, the previous one and whether the change is good for the economy."""
    def last_two(s: pd.Series):
        s = s.dropna()
        return s.iloc[-1], s.iloc[-2], s.index[-1], s

    out = []
    pay = data["PAYEMS"].dropna().diff()
    v, p, d, s = last_two(pay)
    out.append(dict(name="Payrolls", sub="jobs added in the month", value=f"{v:+,.0f}k",
                    prev=f"{p:+,.0f}k", up=v > p, good_if_up=True, date=d, trend=s.iloc[-24:]))
    v, p, d, s = last_two(data["UNRATE"])
    out.append(dict(name="Unemployment rate", sub="% of the labour force", value=f"{v:.1f}%",
                    prev=f"{p:.1f}%", up=v > p, good_if_up=False, date=d, trend=s.iloc[-24:]))
    claims = data["ICSA"].dropna().rolling(4).mean() / 1000
    v, p, d, s = last_two(claims)
    out.append(dict(name="Jobless claims", sub="new claims, 4-week average", value=f"{v:,.0f}k",
                    prev=f"{p:,.0f}k", up=v > p, good_if_up=False, date=d, trend=s.iloc[-52:]))
    pce = data["PCEPILFE"].dropna()
    pce = (pce / pce.shift(12) - 1) * 100
    v, p, d, s = last_two(pce)
    out.append(dict(name="Core PCE inflation", sub="y/y, the Fed's target measure",
                    value=f"{v:.2f}%", prev=f"{p:.2f}%", up=v > p, good_if_up=False, date=d,
                    trend=s.iloc[-24:]))
    rs = data["RSAFS"].dropna().pct_change() * 100
    v, p, d, s = last_two(rs)
    out.append(dict(name="Retail sales", sub="m/m, nominal", value=f"{v:+.1f}%",
                    prev=f"{p:+.1f}%", up=v > p, good_if_up=True, date=d, trend=s.iloc[-24:]))
    ip = data["INDPRO"].dropna()
    ip = (ip / ip.shift(12) - 1) * 100
    v, p, d, s = last_two(ip)
    out.append(dict(name="Industrial production", sub="y/y", value=f"{v:+.1f}%",
                    prev=f"{p:+.1f}%", up=v > p, good_if_up=True, date=d, trend=s.iloc[-24:]))
    for r in out:  # unchanged at the displayed precision: no direction
        if r["value"] == r["prev"]:
            r["up"] = None
    return out


# --------------------------------------------------------------------------
# 6-7. FX: carry to risk, DXY decomposition
# --------------------------------------------------------------------------
# ICE US Dollar Index: geometric average of six rates (fixed weights since 1999).
# A positive weight means the pair rises when the dollar rises (USD is the base).
DXY_WEIGHTS = {"EURUSD": -0.576, "USDJPY": 0.136, "GBPUSD": -0.119, "USDCAD": 0.091,
               "USDSEK": 0.042, "USDCHF": 0.036}
DXY_NAMES = {"EURUSD": "Euro", "USDJPY": "Yen", "GBPUSD": "Pound", "USDCAD": "Canadian $",
             "USDSEK": "Swedish krona", "USDCHF": "Swiss franc"}


def dxy_contributions(closes: pd.DataFrame, start: pd.Timestamp) -> pd.Series:
    """Each currency's contribution (in %) to the dollar index move since `start`."""
    out = {}
    for pair, w in DXY_WEIGHTS.items():
        s = closes[pair].dropna()
        past = s.loc[:start]
        if past.empty:
            continue
        out[DXY_NAMES[pair]] = w * np.log(s.iloc[-1] / past.iloc[-1]) * 100
    return pd.Series(out)


# Managed exchange rates: the central bank steers the daily moves, so realised volatility
# hides the real (devaluation) risk and the ratio would be meaningless.
MANAGED = {"CNY": "Chinese yuan", "TRY": "Turkish lira"}


def carry_to_risk(closes: pd.DataFrame, usd_pairs: dict[str, str],
                  policy: dict[str, float]) -> pd.DataFrame:
    """Carry vs USD (policy-rate differential, pp) divided by 3-month realised vol (%).
    Managed currencies (MANAGED) are left out."""
    rows = []
    for ccy, pair in usd_pairs.items():
        if ccy in MANAGED:
            continue
        if pair not in closes or ccy not in policy or "USD" not in policy:
            continue
        s = closes[pair].dropna()
        vol = np.log(s).diff().iloc[-63:].std() * np.sqrt(252) * 100
        carry = policy[ccy] - policy["USD"]
        rows.append({"ccy": ccy, "carry": carry, "vol": vol, "ratio": carry / vol})
    return pd.DataFrame(rows).sort_values("ratio")
