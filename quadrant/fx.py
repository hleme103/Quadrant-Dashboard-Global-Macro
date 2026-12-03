"""FX data: currency universe, user-chosen pairs, carry and currency news.

Pair prices: Yahoo Finance ("EURJPY=X" = price of 1 EUR in JPY). Policy rates and
10Y yields come from rates.py / world.py (FRED). The pairs list is saved in
fx_pairs.json.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from quadrant import news as nw

ROOT = Path(__file__).resolve().parent.parent  # project root
PAIRS_FILE = ROOT / "config" / "fx_pairs.json"
GOOGLE_NEWS_URL = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# code -> (name, flag, 10Y FRED id, Google News query, Finnhub keywords)
CURRENCIES = {
    "USD": ("US dollar", "🇺🇸", "DGS10", '"US dollar" OR "Federal Reserve"',
            r"\b(dollar|fed|fomc|powell|treasur\w*)\b"),
    "EUR": ("Euro", "🇪🇺", "IRLTLT01DEM156N", '"euro" (ECB OR "European Central Bank" OR eurozone)',
            r"\b(euro|ecb|lagarde|eurozone|euro zone)\b"),
    "JPY": ("Japanese yen", "🇯🇵", "IRLTLT01JPM156N", '"yen" OR "Bank of Japan"',
            r"\b(yen|boj|bank of japan|ueda)\b"),
    "GBP": ("British pound", "🇬🇧", "IRLTLT01GBM156N", '"sterling" OR "Bank of England"',
            r"\b(sterling|pound|bank of england|boe|gilts?)\b"),
    "CHF": ("Swiss franc", "🇨🇭", "IRLTLT01CHM156N", '"Swiss franc" OR "Swiss National Bank"',
            r"\b(swiss franc|snb|swiss national bank)\b"),
    "CAD": ("Canadian dollar", "🇨🇦", "IRLTLT01CAM156N", '"Canadian dollar" OR "Bank of Canada"',
            r"\b(canadian dollar|loonie|bank of canada)\b"),
    "AUD": ("Australian dollar", "🇦🇺", "IRLTLT01AUM156N", '"Australian dollar" OR "Reserve Bank of Australia"',
            r"\b(australian dollar|aussie|rba)\b"),
    "NZD": ("New Zealand dollar", "🇳🇿", "IRLTLT01NZM156N", '"New Zealand dollar" OR "Reserve Bank of New Zealand"',
            r"\b(new zealand dollar|kiwi|rbnz)\b"),
    "SEK": ("Swedish krona", "🇸🇪", "IRLTLT01SEM156N", '"Swedish krona" OR Riksbank',
            r"\b(krona|riksbank)\b"),
    "NOK": ("Norwegian krone", "🇳🇴", "IRLTLT01NOM156N", '"Norwegian krone" OR "Norges Bank"',
            r"\b(krone|norges bank)\b"),
    "CNY": ("Chinese yuan", "🇨🇳", None, 'yuan OR "People\'s Bank of China" OR PBOC',
            r"\b(yuan|renminbi|pboc)\b"),
    "MXN": ("Mexican peso", "🇲🇽", "IRLTLT01MXM156N", '"Mexican peso" OR Banxico',
            r"\b(mexican peso|banxico)\b"),
    "BRL": ("Brazilian real", "🇧🇷", None, '"Brazilian real" OR "Brazil central bank"',
            r"\b(brazilian real|brazil.{0,10}central bank)\b"),
    "INR": ("Indian rupee", "🇮🇳", None, '"Indian rupee" OR "Reserve Bank of India"',
            r"\b(rupee|reserve bank of india|rbi)\b"),
    "KRW": ("Korean won", "🇰🇷", "IRLTLT01KRM156N", '"Korean won" OR "Bank of Korea"',
            r"\b(korean won|bank of korea)\b"),
    "ZAR": ("South African rand", "🇿🇦", "IRLTLT01ZAM156N", '"South African rand" OR "SARB"',
            r"\b(rand|sarb)\b"),
    "TRY": ("Turkish lira", "🇹🇷", None, '"Turkish lira" OR "Turkish central bank"',
            r"\b(lira|turkish central bank)\b"),
}
DEFAULT_PAIRS = ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCAD", "EURJPY",
                 "EURGBP", "USDCNY", "USDMXN"]


def ticker(pair: str) -> str:
    return f"{pair}=X"


def label(pair: str) -> str:
    return f"{pair[:3]}/{pair[3:]}"


def load_pairs() -> list[str]:
    try:
        return json.loads(PAIRS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return list(DEFAULT_PAIRS)


def save_pairs(pairs: list[str]) -> None:
    PAIRS_FILE.write_text(json.dumps(pairs, indent=2), encoding="utf-8")


def load_closes(pairs: list[str]) -> pd.DataFrame:
    """Five years of daily closes, one column per pair code (e.g. 'EURUSD')."""
    raw = yf.download([ticker(p) for p in pairs], period="5y", auto_adjust=True,
                      progress=False)["Close"]
    if isinstance(raw, pd.Series):
        raw = raw.to_frame(ticker(pairs[0]))
    raw.columns = [c.replace("=X", "") for c in raw.columns]
    raw.index = pd.to_datetime(raw.index).tz_localize(None)
    return raw.rename_axis(columns=None)


def pair_table(closes: pd.DataFrame, pairs: list[str], policy: dict[str, float],
               ten_year: dict[str, float]) -> pd.DataFrame:
    """Rate, % changes, realised vol and carry (base minus quote policy rate) per pair."""
    rows = []
    for p in pairs:
        if p not in closes.columns:
            continue
        s = closes[p].dropna()
        if len(s) < 30:
            continue
        last, end = s.iloc[-1], s.index[-1]

        def since(date):
            past = s.loc[:date]
            return last / past.iloc[-1] - 1 if not past.empty else np.nan

        base, quote = p[:3], p[3:]
        carry = (policy.get(base, np.nan) - policy.get(quote, np.nan))
        rows.append({
            "pair": p, "label": label(p), "last": last,
            "1D": last / s.iloc[-2] - 1, "1W": since(end - pd.DateOffset(weeks=1)),
            "1M": since(end - pd.DateOffset(months=1)),
            "YTD": since(pd.Timestamp(end.year - 1, 12, 31)),
            "1Y": since(end - pd.DateOffset(years=1)),
            "vol_3m": np.log(s).diff().loc[end - pd.DateOffset(months=3):].std() * np.sqrt(252),
            "carry": carry,
            "y10_diff": ten_year.get(base, np.nan) - ten_year.get(quote, np.nan),
            "trend": s.loc[end - pd.DateOffset(months=3):].round(5).tolist(),
        })
    return pd.DataFrame(rows)


def currency_news(code: str, finnhub_items: list[dict], count: int = 4,
                  trusted_only: bool = True) -> list[dict]:
    """Latest dispatches on a currency or its central bank: Finnhub + Google News."""
    name, _, _, query, pattern = CURRENCIES[code]
    regex = re.compile(pattern, re.IGNORECASE)
    items = [i for i in finnhub_items if regex.search(f"{i['headline']} {i['summary']}")]
    url = GOOGLE_NEWS_URL.format(q=urllib.parse.quote(f"({query}) when:7d"))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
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
            items.append({"headline": title, "source": source.replace(".com", ""),
                          "summary": "", "datetime": when, "url": it.findtext("link") or "",
                          "category": category, "color": color,
                          "image": nw.placeholder_image(category, color), "score": 0,
                          "fallback": False})
    except Exception:
        pass
    seen, out = set(), []
    for item in sorted(items, key=lambda i: i["datetime"], reverse=True):
        key = re.sub(r"[^a-z0-9]+", " ", item["headline"].lower())[:60]
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out[:count]
