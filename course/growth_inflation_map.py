"""Mini-project C - Session 7 - Growth-inflation Map B.

Labels trading days into four Map B boxes and prints a table of mean excess
returns vs cash by box.

Map B asks: versus the previous print, did growth move up or down? Same for
inflation. A new print only starts labelling from the NEXT trading day.
Boxes: g_up__pi_up, g_up__pi_down, g_down__pi_up, g_down__pi_down.

No Bloomberg on a laptop, so free substitutes are used:

    short name   lab (Bloomberg)              laptop substitute (yfinance)
    spx_tr       SPXT Index                   ^SP500TR  (S&P 500 total return)
    ust_tr       LUATTRUU Index               VFITX     (intermediate Treasury fund, adj. close)
    cash         GB3 Govt (annualised %)      ^IRX      (13-week T-bill yield, %)
    gold         XAU Curncy                   GC=F
    copper       GSCI copper ER               HG=F
    wheat        GSCI wheat ER                ZW=F
    crude        GSCI crude ER                CL=F
    dxy          DXY Curncy                   DX-Y.NYB

Macro first prints come from ALFRED (St. Louis Fed vintage archive):
    growth    = real GDP q/q annualised growth, advance estimate (GDPC1)
    inflation = CPI y/y, NSA (CPIAUCNS - never revised, so latest = first print)
GDP release dates are found by probing ALFRED vintages (first probe date on
which the print was visible: never early, at most a week late). CPI is dated
on the 20th of the following month (CPI comes out mid-month), with the two
shutdown-delayed releases set by hand.

Downloads are saved to data/prices.csv and data/releases.csv.

Run with:
    uv run python course/growth_inflation_map.py            # download, then compute
    uv run python course/growth_inflation_map.py --offline  # reuse data/*.csv
"""

import sys
import time
from pathlib import Path
from urllib.error import HTTPError

import numpy as np
import pandas as pd
import yfinance as yf

START = "2000-01-01"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

ASSETS = {
    "spx_tr": "^SP500TR",
    "ust_tr": "VFITX",
    "cash": "^IRX",
    "gold": "GC=F",
    "copper": "HG=F",
    "wheat": "ZW=F",
    "crude": "CL=F",
    "dxy": "DX-Y.NYB",
}
BOXES = ["g_down__pi_down", "g_down__pi_up", "g_up__pi_down", "g_up__pi_up"]
BOX_MEANING = {
    "g_up__pi_up": "growth accelerating, inflation rising",
    "g_up__pi_down": "growth accelerating, inflation slowing",
    "g_down__pi_up": "growth slowing, inflation rising",
    "g_down__pi_down": "growth slowing, inflation slowing",
}

ALFRED_URL = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={sid}&vintage_date={date}"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
# Probe offsets (days after the quarter ends) used to find when advance GDP came out
# (normally ~4 weeks after the quarter; later after government shutdowns).
GDP_PROBES = [31, 38, 45, 60, 75, 90]
# CPI normally comes out mid-month for the previous month: we date it on the 20th of the
# next month (never early), except these releases delayed by government shutdowns.
CPI_RELEASE_DAY = 20
CPI_LATE_RELEASES = {"2013-09-01": "2013-10-30", "2025-09-01": "2025-10-24"}
PAUSE_SECONDS = 1.0  # be polite to the St. Louis Fed servers


# --------------------------------------------------------------------------
# Download
# --------------------------------------------------------------------------
def download_prices(start: str = START) -> pd.DataFrame:
    """Daily closes (cash = yield in %), one column per short name."""
    raw = yf.download(list(ASSETS.values()), start=start, auto_adjust=True, progress=False)["Close"]
    prices = raw.rename(columns={v: k for k, v in ASSETS.items()})[list(ASSETS)]
    return prices.dropna(how="all").rename_axis(columns=None)


def _read_fred_csv(url: str) -> pd.Series:
    """Read a FRED/ALFRED csv, retrying with a growing pause if the server rate-limits us."""
    for wait in [0, 30, 60, 120]:
        time.sleep(wait or PAUSE_SECONDS)
        try:
            df = pd.read_csv(url, parse_dates=["observation_date"],
                             index_col="observation_date", na_values=".")
            return df.iloc[:, 0].dropna()
        except HTTPError as err:
            if err.code not in (403, 429):
                raise
            print(f"   St. Louis Fed server busy (HTTP {err.code}), retrying...")
    raise RuntimeError("FRED/ALFRED refused the download; try again later or use --offline")


def _gdp_first_prints(start: pd.Timestamp) -> pd.DataFrame:
    """Advance-estimate real GDP growth (q/q annualised, %) and the date it was first visible."""
    rows = []
    for quarter in pd.date_range(start, pd.Timestamp.today(), freq="QS"):
        quarter_end = quarter + pd.offsets.QuarterEnd(0)
        for days in GDP_PROBES:
            date = quarter_end + pd.Timedelta(days=days)
            if date > pd.Timestamp.today():
                break
            vintage = _read_fred_csv(
                ALFRED_URL.format(sid="GDPC1", date=date.strftime("%Y-%m-%d")))
            if quarter in vintage.index:
                previous = vintage.get(quarter - pd.DateOffset(months=3), np.nan)
                growth = ((vintage.loc[quarter] / previous) ** 4 - 1) * 100
                rows.append({"series": "gdp", "release_date": date, "period": quarter,
                             "value": growth})
                break
    return pd.DataFrame(rows)


def _cpi_first_prints(start: pd.Timestamp) -> pd.DataFrame:
    """CPI y/y inflation (%, NSA: never revised, so today's value is the first print)."""
    cpi = _read_fred_csv(FRED_URL.format(sid="CPIAUCNS"))
    yoy = (cpi / cpi.shift(12, freq="MS").reindex(cpi.index) - 1) * 100
    yoy = yoy.loc[start:].dropna()  # drops months whose base was never published (Oct 2025)
    release = [
        pd.Timestamp(CPI_LATE_RELEASES.get(f"{m:%Y-%m-%d}",
                     m + pd.DateOffset(months=1, days=CPI_RELEASE_DAY - 1)))
        for m in yoy.index
    ]
    return pd.DataFrame({"series": "cpi", "release_date": release, "period": yoy.index,
                         "value": yoy.values})


def download_releases(start: str = START) -> pd.DataFrame:
    """First prints of growth (GDP) and inflation (CPI) with their release dates."""
    first = pd.Timestamp(start) - pd.DateOffset(months=6)  # one print before START, to diff
    releases = pd.concat([_gdp_first_prints(first), _cpi_first_prints(first)])
    releases = releases[releases["release_date"] <= pd.Timestamp.today()].dropna(subset=["value"])
    return releases.sort_values(["series", "release_date"]).reset_index(drop=True)


def download_all(offline: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Prices and macro releases; saved to (or, offline, read from) data/*.csv."""
    prices_csv, releases_csv = DATA_DIR / "prices.csv", DATA_DIR / "releases.csv"
    if offline:
        prices = pd.read_csv(prices_csv, parse_dates=["Date"], index_col="Date")
        releases = pd.read_csv(releases_csv, parse_dates=["release_date", "period"])
        return prices, releases
    prices, releases = download_prices(), download_releases()
    DATA_DIR.mkdir(exist_ok=True)
    prices.rename_axis("Date").to_csv(prices_csv)
    releases.to_csv(releases_csv, index=False)
    return prices, releases


# --------------------------------------------------------------------------
# Returns, Map B labels, mean excess by box
# --------------------------------------------------------------------------
def make_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Daily log returns of the assets; cash = daily log return from the T-bill yield."""
    assets = prices.drop(columns="cash")
    with np.errstate(divide="ignore", invalid="ignore"):  # crude went negative in April 2020
        returns = np.log(assets / assets.shift(1))
    returns = returns.replace([np.inf, -np.inf], np.nan)
    # Yield known at yesterday's close earns today's carry: log1p((y/100)/252)
    returns["cash"] = np.log1p(prices["cash"].ffill().shift(1) / 100 / 252)
    returns = returns.iloc[1:]
    return returns.loc[returns.index >= START]


def make_map_b(releases: pd.DataFrame, trading_days: pd.DatetimeIndex) -> pd.Series:
    """Map B box for each trading day (NaN before the first growth and inflation changes)."""
    direction = {}
    for name, leg in [("gdp", "g"), ("cpi", "pi")]:
        r = releases[releases["series"] == name].sort_values("release_date")
        change = r["value"].diff()
        signs = pd.Series(np.where(change > 0, f"{leg}_up", f"{leg}_down"),
                          index=r["release_date"].values)[change.notna().values]
        # A print only labels from the NEXT trading day: position of the first day > release date.
        pos = trading_days.searchsorted(signs.index, side="right")
        keep = pos < len(trading_days)
        on_day = pd.Series(signs.values[keep], index=trading_days[pos[keep]])
        on_day = on_day[~on_day.index.duplicated(keep="last")]
        direction[leg] = on_day.reindex(trading_days).ffill()
    labels = direction["g"] + "__" + direction["pi"]
    return labels.rename("box")


def mean_excess_by_box(returns: pd.DataFrame, boxes: pd.Series) -> pd.DataFrame:
    """Mean daily (asset log return - cash log return) on each box's days, x 252."""
    excess = returns.drop(columns="cash").sub(returns["cash"], axis=0)
    table = excess.groupby(boxes).mean() * 252
    return table.reindex(BOXES).rename_axis("box")


def run_map_b(offline: bool = False, verbose: bool = True):
    """Full pipeline; returns (returns, boxes, table, releases)."""
    log = print if verbose else (lambda *a, **k: None)
    prices, releases = download_all(offline)
    counts = releases["series"].value_counts().to_dict()
    log(f"OK download_all: {prices.shape} releases by series: {counts}")

    returns = make_returns(prices)
    log(f"OK make_returns: {returns.shape} {returns.index[0]:%Y-%m-%d} -> {returns.index[-1]:%Y-%m-%d}")

    boxes = make_map_b(releases, returns.index)
    log(f"OK make_map_b: labeled days {boxes.notna().sum()} of {len(boxes)}")

    table = mean_excess_by_box(returns, boxes)
    log(f"OK mean_excess_by_box: boxes {list(table.index)}")
    return returns, boxes, table, releases


def main() -> None:
    _, boxes, table, _ = run_map_b(offline="--offline" in sys.argv)
    print()
    print("Map B - mean excess vs cash (x252):")
    print()
    print(table.round(3).to_string())
    print()
    latest = boxes.dropna().iloc[-1]
    print(f"Latest Map B: {latest}  ({BOX_MEANING[latest]})")


if __name__ == "__main__":
    main()
