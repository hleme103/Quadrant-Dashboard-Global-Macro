"""Country data for the interactive world map.

For each country: main equity index and currency vs USD (Yahoo Finance via
yfinance), 10-year government bond yield (FRED: daily US Treasury rate for the
US, monthly OECD long-term rate for the others), and news matched on country
keywords in the Finnhub feed.
"""

from __future__ import annotations

import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import numpy as np
import pandas as pd

from quadrant import news as nw

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={ids}"

# iso3: (name, index ticker, index name, fx ticker, fx quoted as USD per local?,
#        FRED 10Y id or None, news keywords)
COUNTRIES = {
    "USA": ("United States", "^GSPC", "S&P 500", None, None, "DGS10",
            r"\b(u\.s\.|united states|america\w*|fed|fomc|powell|wall street|treasur\w*|"
            r"washington|trump|white house|congress)\b"),
    "CAN": ("Canada", "^GSPTSE", "S&P/TSX", "CAD=X", False, "IRLTLT01CAM156N",
            r"\b(canad\w*|bank of canada|ottawa|toronto|loonie)\b"),
    "MEX": ("Mexico", "^MXX", "IPC", "MXN=X", False, "IRLTLT01MXM156N",
            r"\b(mexic\w*|banxico|peso)\b"),
    "BRA": ("Brazil", "^BVSP", "Ibovespa", "BRL=X", False, None,
            r"\b(brazil\w*|lula|petrobras|sao paulo)\b"),
    "GBR": ("United Kingdom", "^FTSE", "FTSE 100", "GBPUSD=X", True, "IRLTLT01GBM156N",
            r"\b(uk|u\.k\.|britain|british|england|bank of england|boe|london|sterling|"
            r"gilts?|starmer|reeves)\b"),
    "FRA": ("France", "^FCHI", "CAC 40", "EURUSD=X", True, "IRLTLT01FRM156N",
            r"\b(france|french|paris|macron|oats?)\b"),
    "DEU": ("Germany", "^GDAXI", "DAX", "EURUSD=X", True, "IRLTLT01DEM156N",
            r"\b(german\w*|berlin|bunds?|merz|frankfurt|bundesbank)\b"),
    "ITA": ("Italy", "FTSEMIB.MI", "FTSE MIB", "EURUSD=X", True, "IRLTLT01ITM156N",
            r"\b(ital\w*|rome|milan|meloni|btps?)\b"),
    "ESP": ("Spain", "^IBEX", "IBEX 35", "EURUSD=X", True, "IRLTLT01ESM156N",
            r"\b(spain|spanish|madrid)\b"),
    "NLD": ("Netherlands", "^AEX", "AEX", "EURUSD=X", True, "IRLTLT01NLM156N",
            r"\b(netherlands|dutch|amsterdam)\b"),
    "CHE": ("Switzerland", "^SSMI", "SMI", "CHF=X", False, "IRLTLT01CHM156N",
            r"\b(switzerland|swiss|snb|zurich|franc)\b"),
    "TUR": ("Turkey", "XU100.IS", "BIST 100", "TRY=X", False, None,
            r"\b(turk\w*|ankara|istanbul|lira|erdogan)\b"),
    "ZAF": ("South Africa", "^J203.JO", "JSE All Share", "ZAR=X", False, "IRLTLT01ZAM156N",
            r"\b(south africa\w*|johannesburg|rand)\b"),
    "IND": ("India", "^NSEI", "Nifty 50", "INR=X", False, None,
            r"\b(india\w*|rbi|modi|mumbai|rupee|new delhi)\b"),
    "CHN": ("China", "000001.SS", "Shanghai Composite", "CNY=X", False, None,
            r"\b(china|chinese|beijing|shanghai|pboc|yuan|xi jinping|xi)\b"),
    "HKG": ("Hong Kong", "^HSI", "Hang Seng", "HKD=X", False, None,
            r"\b(hong kong|hang seng)\b"),
    "TWN": ("Taiwan", "^TWII", "TAIEX", "TWD=X", False, None,
            r"\b(taiwan\w*|taipei|tsmc)\b"),
    "KOR": ("South Korea", "^KS11", "KOSPI", "KRW=X", False, "IRLTLT01KRM156N",
            r"\b(south korea\w*|korea\w*|seoul|samsung)\b"),
    "JPN": ("Japan", "^N225", "Nikkei 225", "JPY=X", False, "IRLTLT01JPM156N",
            r"\b(japan\w*|tokyo|boj|bank of japan|yen|nikkei|jgbs?|takaichi|ueda)\b"),
    "SGP": ("Singapore", "^STI", "Straits Times", "SGD=X", False, None,
            r"\b(singapore\w*)\b"),
    "AUS": ("Australia", "^AXJO", "ASX 200", "AUDUSD=X", True, "IRLTLT01AUM156N",
            r"\b(australia\w*|rba|sydney|aussie)\b"),
}

METRICS = {
    "Equity index 1D": ("eq", "1D"),
    "Equity index 1M": ("eq", "1M"),
    "Equity index YTD": ("eq", "YTD"),
    "Currency vs USD 1M": ("fx", "1M"),
    "Currency vs USD YTD": ("fx", "YTD"),
    "10Y yield level": ("y10", "level"),
}


def fx_label(fx: str) -> str:
    """Market quote of a Yahoo FX ticker: 'BRL=X' -> 'USD/BRL', 'GBPUSD=X' -> 'GBP/USD'."""
    code = fx.replace("=X", "")
    return f"{code[:3]}/{code[3:]}" if len(code) == 6 else f"USD/{code}"


def yahoo_tickers() -> list[str]:
    tickers = []
    for _, idx, _, fx, _, _, _ in COUNTRIES.values():
        tickers += [idx] + ([fx] if fx else [])
    return list(dict.fromkeys(tickers))


def load_yields() -> pd.DataFrame:
    """10Y yields: one column per FRED id (US daily, others monthly OECD averages)."""
    # One request per series: FRED answers a long multi-series request with a zip file.
    columns = {}
    for sid in sorted({c[5] for c in COUNTRIES.values() if c[5]}):
        try:
            s = pd.read_csv(FRED_URL.format(ids=sid), parse_dates=["observation_date"],
                            index_col="observation_date", na_values=".")[sid]
        except Exception:
            continue  # leave that country's yield empty
        columns[sid] = s.loc[s.index >= pd.Timestamp.today() - pd.DateOffset(years=3)]
        time.sleep(0.3)
    return pd.DataFrame(columns)


def country_table(perf: pd.DataFrame, yields: pd.DataFrame) -> pd.DataFrame:
    """One row per country: equity and FX changes (FX as local currency vs USD), 10Y yield."""
    by = perf.set_index("ticker")
    rows = []
    for iso, (name, idx, idx_name, fx, usd_per_local, y_id, _) in COUNTRIES.items():
        row = {"iso3": iso, "country": name, "index": idx_name, "index_ticker": idx}
        for h in ["1D", "1M", "YTD", "1Y"]:
            row[f"eq_{h}"] = by.loc[idx, h] if idx in by.index else np.nan
            if fx is None:  # the US dollar itself
                row[f"fx_{h}"] = 0.0
            elif fx in by.index:
                r = by.loc[fx, h]
                # USD/XXX quotes: the local currency gains when the quote falls
                row[f"fx_{h}"] = r if usd_per_local else 1 / (1 + r) - 1
            else:
                row[f"fx_{h}"] = np.nan
        row["fx_ticker"] = fx
        row["fx_last"] = by.loc[fx, "last"] if fx in by.index else np.nan
        row["y10_level"], row["y10_date"], row["y10_freq"] = np.nan, None, None
        if y_id and y_id in yields.columns:
            s = yields[y_id].dropna()
            if not s.empty:
                row["y10_level"], row["y10_date"] = s.iloc[-1], s.index[-1]
                row["y10_freq"] = "daily" if y_id == "DGS10" else "monthly avg"
                prev = s.loc[: s.index[-1] - pd.DateOffset(months=1)]
                row["y10_chg_1M"] = (s.iloc[-1] - prev.iloc[-1]) * 100 if not prev.empty else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def country_news(items: list[dict], iso3: str) -> list[dict]:
    """Dispatches whose headline or summary mentions the country."""
    pattern = re.compile(COUNTRIES[iso3][6], re.IGNORECASE)
    return [i for i in items if pattern.search(f"{i['headline']} {i['summary']}")]


GOOGLE_NEWS_URL = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"


def google_news(iso3: str, trusted_only: bool = True, days: int = 7) -> list[dict]:
    """Country headlines from the Google News RSS search (free, no key), same item
    format as news.news(). Google News only lists the articles: each link opens the
    publisher's page."""
    name = COUNTRIES[iso3][0]
    query = (f'"{name}" (economy OR markets OR stocks OR bonds OR "central bank" OR '
             f'inflation OR currency) when:{days}d')
    url = GOOGLE_NEWS_URL.format(q=urllib.parse.quote(query))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
    except Exception:
        return []
    items = []
    for it in root.findall("./channel/item"):
        source = it.findtext("source") or ""
        if trusted_only and not nw.is_trusted(source):
            continue
        title = it.findtext("title") or ""
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3]
        try:
            when = int(parsedate_to_datetime(it.findtext("pubDate")).timestamp() * 1000)
        except (TypeError, ValueError):
            when = 0
        category, color = nw.categorize(title)
        items.append({"headline": title, "source": source.replace(".com", ""), "summary": "",
                      "datetime": when, "url": it.findtext("link") or "",
                      "category": category, "color": color,
                      "image": nw.placeholder_image(category, color),
                      "score": nw.importance({"source": source, "headline": title}),
                      "fallback": False})
    return items


def country_feed(iso3: str, finnhub_items: list[dict], trusted_only: bool = True,
                 count: int = 12) -> list[dict]:
    """Finnhub dispatches mentioning the country + Google News country search,
    de-duplicated, newest first."""
    merged, seen = [], set()
    for item in country_news(finnhub_items, iso3) + google_news(iso3, trusted_only):
        key = re.sub(r"[^a-z0-9]+", " ", item["headline"].lower()).strip()[:60]
        if key not in seen:
            seen.add(key)
            merged.append(item)
    return sorted(merged, key=lambda i: i["datetime"], reverse=True)[:count]
