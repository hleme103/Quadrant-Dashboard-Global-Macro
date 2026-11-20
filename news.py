"""Market news feed (Finnhub) with importance scoring, categories and a Claude note.

Same design as the Winterbond /news feed, adapted to this Streamlit app:
- the API key stays server-side (read from .env, never shown in the page);
- near-duplicate headlines are removed (first 60 normalised characters);
- importance score: +3 recognised source, +1 per macro keyword (max 5);
- last 24 h first (by score, then time), older dispatches only fill the gap;
- a regex on the headline gives a category and its colour;
- image: the article photo, else an SVG gradient in the category colour;
- fallback list of generic headlines if there is no key or the API fails;
- `article_note()` writes a 120-150 word note with Claude if ANTHROPIC_API_KEY is set.

Keys go in a .env file at the project root (ignored by git):
    FINNHUB_KEY=...
    ANTHROPIC_API_KEY=...      (optional)
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
FINNHUB_URL = "https://finnhub.io/api/v1/news?category=general&token={key}"
NOTE_MODEL = "claude-haiku-5-5"  # current Haiku: fast and cheap for a short note


# --------------------------------------------------------------------------
# .env
# --------------------------------------------------------------------------
def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Load KEY=VALUE lines from .env into os.environ (existing variables win)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key.strip(), value)


load_dotenv()


def has_finnhub_key() -> bool:
    return bool(os.environ.get("FINNHUB_KEY"))


def has_claude_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


# --------------------------------------------------------------------------
# Scoring and categories
# --------------------------------------------------------------------------
TRUSTED_SOURCES = (
    "reuters", "bloomberg", "cnbc", "financial times", "ft.com", "wsj", "wall street journal",
    "marketwatch", "barron", "economist", "associated press", "ap news", "nikkei", "axios",
)
MACRO_KEYWORDS = (
    "fed", "fomc", "powell", "ecb", "lagarde", "boj", "central bank", "inflation", "cpi", "pce",
    "rate", "yield", "treasur", "bond", "oil", "crude", "opec", "gold", "dollar", "euro", "yen",
    "earnings", "results", "vix", "volatility", "gdp", "jobs", "payroll", "unemployment",
    "recession", "tariff", "stocks", "s&p", "nasdaq", "dow", "credit", "default", "china",
)

CATEGORIES = [  # first match wins
    ("Oil", "#E8833A", r"\b(oil|crude|brent|wti|opec|gasoline|natural gas|lng)\b"),
    ("Rates", "#4C9AFF", r"\b(fed|fomc|powell|ecb|boj|boe|rates?|yields?|treasur\w*|bonds?|central bank)\b"),
    ("Volatility", "#E5484D", r"\b(vix|volatil\w*|sell-?off|turmoil|crash|panic)\b"),
    ("FX", "#30A46C", r"\b(dollar|euro|yen|yuan|sterling|pound|currenc\w*|forex|fx)\b"),
    ("Metals", "#F5A524", r"\b(gold|silver|copper|platinum|metals?|lithium)\b"),
    ("Equities", "#8E4EC6", r"\b(stocks?|shares|equit\w*|s&p|nasdaq|dow|earnings|ipo|rally)\b"),
    ("Credit", "#12A594", r"\b(credit|default|spreads?|high-?yield|junk|debt|downgrade)\b"),
    ("Global", "#0091FF", r"\b(china|europe|japan|india|emerging|g7|g20|imf|tariffs?|trade war|war)\b"),
]
DEFAULT_CATEGORY = ("Markets", "#7C8A9E")

# Context shown at once when a dispatch is opened (no facts, just what to watch).
CATEGORY_CONTEXT = {
    "Oil": "Oil headlines feed straight into headline inflation, breakevens and the terms of "
           "trade of energy importers versus exporters. On a macro desk, watch how front-month "
           "crude, the curve's carry and energy-sensitive currencies (CAD, NOK) react.",
    "Rates": "Rates news moves the price of money for every asset: the front end reflects the "
             "expected policy path, the long end term premium and growth expectations. Watch 2y "
             "vs 10y, real yields and the dollar's response.",
    "Volatility": "Volatility headlines are about risk appetite. Watch whether the move is "
                  "confined to equities or spreads to credit spreads, rates and FX carry trades.",
    "FX": "Currency moves reprice global earnings, commodity prices and financial conditions. "
          "Watch the dollar index, rate differentials and safe-haven flows (JPY, CHF).",
    "Metals": "Gold reacts to real yields, the dollar and hedging demand; industrial metals "
              "track the global manufacturing cycle and China.",
    "Equities": "Equity news is read through earnings, discount rates and positioning. Watch "
                "breadth, sector leadership and the stock-bond correlation.",
    "Credit": "Credit headlines signal funding stress or relief. Watch high-yield spreads, "
              "issuance and whether equity volatility confirms the move.",
    "Global": "Global and policy headlines change growth and inflation expectations across "
              "regions. Watch the local currency, sovereign yields and commodity exposure.",
    "Markets": "Cross-asset headline: check which of growth, inflation, policy or risk appetite "
               "it affects, then look at equities, rates, the dollar and commodities together.",
}

# Shown when there is no Finnhub key or the API fails.
WORLD_POOL = [
    ("Central banks remain in focus as markets track the policy path", "Rates"),
    ("Treasury yields and the dollar set the tone for global assets", "Rates"),
    ("Oil prices respond to supply headlines and demand data", "Oil"),
    ("Equity investors weigh earnings against valuation", "Equities"),
    ("Gold tracks real yields and safe-haven demand", "Metals"),
    ("Currency markets react to shifting rate differentials", "FX"),
    ("Credit spreads offer a read on corporate funding conditions", "Credit"),
    ("Global growth data feed into the inflation outlook", "Global"),
]


def categorize(headline: str) -> tuple[str, str]:
    text = headline.lower()
    for name, color, pattern in CATEGORIES:
        if re.search(pattern, text):
            return name, color
    return DEFAULT_CATEGORY


def importance(item: dict) -> int:
    source = (item.get("source") or "").lower()
    text = f"{item.get('headline', '')} {item.get('summary', '')}".lower()
    score = 3 if any(s in source for s in TRUSTED_SOURCES) else 0
    hits = sum(1 for k in MACRO_KEYWORDS if re.search(rf"\b{re.escape(k)}", text))
    return score + min(hits, 5)


def _dedupe_key(headline: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", headline.lower()).strip()[:60]


def placeholder_image(category: str, color: str) -> str:
    """SVG gradient in the category colour, as a data URI."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{color}"/><stop offset="1" stop-color="#0E1117"/>'
        "</linearGradient></defs>"
        '<rect width="640" height="360" fill="url(#g)"/></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def _is_logo(url: str) -> bool:
    return not url or "logo" in url.lower()


# --------------------------------------------------------------------------
# Feed
# --------------------------------------------------------------------------
def _fetch_finnhub(key: str) -> list[dict]:
    req = urllib.request.Request(FINNHUB_URL.format(key=urllib.parse.quote(key)),
                                 headers={"User-Agent": "macro-desk-monitor"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fallback_feed(count: int) -> list[dict]:
    now_ms = int(time.time() * 1000)
    items = []
    for headline, category in WORLD_POOL[:count]:
        color = dict((c[0], c[1]) for c in CATEGORIES).get(category, DEFAULT_CATEGORY[1])
        items.append({"headline": headline, "source": "Placeholder", "summary": "",
                      "datetime": now_ms, "url": "", "category": category, "color": color,
                      "image": placeholder_image(category, color), "score": 0,
                      "fallback": True})
    return items


def is_trusted(source: str) -> bool:
    source = (source or "").lower()
    return any(s in source for s in TRUSTED_SOURCES)


def news(count: int = 24, trusted_only: bool = False) -> list[dict]:
    """Most important dispatches of the day: {headline, source, summary, datetime (ms), url,
    image, category, color, score}. With trusted_only, keep only recognised publishers
    (Reuters, Bloomberg, CNBC, FT, WSJ, MarketWatch...). Falls back to generic headlines
    without a key."""
    key = os.environ.get("FINNHUB_KEY")
    if not key:
        return fallback_feed(min(count, len(WORLD_POOL)))
    try:
        raw = _fetch_finnhub(key)
    except Exception:
        return fallback_feed(min(count, len(WORLD_POOL)))

    seen, items = set(), []
    for r in raw:
        headline = (r.get("headline") or "").strip()
        if not headline or (trusted_only and not is_trusted(r.get("source"))):
            continue
        k = _dedupe_key(headline)
        if k in seen:
            continue
        seen.add(k)
        category, color = categorize(headline)
        image = r.get("image") or ""
        items.append({
            "headline": headline,
            "source": r.get("source") or "",
            "summary": (r.get("summary") or "").strip(),
            "datetime": int(r.get("datetime") or 0) * 1000,  # Finnhub gives seconds
            "url": r.get("url") or "",
            "category": category,
            "color": color,
            "image": placeholder_image(category, color) if _is_logo(image) else image,
            "score": importance(r),
            "fallback": False,
        })

    cutoff = (time.time() - 24 * 3600) * 1000
    recent = sorted((i for i in items if i["datetime"] >= cutoff),
                    key=lambda i: (i["score"], i["datetime"]), reverse=True)
    older = sorted((i for i in items if i["datetime"] < cutoff),
                   key=lambda i: i["datetime"], reverse=True)
    feed = (recent + older)[:count]
    return feed or fallback_feed(min(count, len(WORLD_POOL)))


# --------------------------------------------------------------------------
# Claude note
# --------------------------------------------------------------------------
NOTE_SYSTEM = (
    "You write short notes for a global macro desk monitor. Given a news headline and its "
    "summary, write 120 to 150 words in English explaining why this matters for a cross-asset "
    "macro investor: which of growth, inflation, policy or risk appetite it touches, and which "
    "markets (equities, rates, the dollar, commodities, credit) are most exposed. "
    "Rules: use only facts present in the headline and summary, never add numbers, names or "
    "events that are not there; do not forecast prices or give buy/sell recommendations. "
    "Plain prose, one or two paragraphs, no title, no bullet points."
)


def article_note(headline: str, summary: str) -> str:
    """120-150 word Claude note, or '' if there is no ANTHROPIC_API_KEY or the call fails."""
    if not has_claude_key():
        return ""
    import anthropic

    client = anthropic.Anthropic()
    try:
        response = client.messages.create(
            model=NOTE_MODEL,
            max_tokens=2048,
            output_config={"effort": "low"},
            system=NOTE_SYSTEM,
            messages=[{"role": "user",
                       "content": f"Headline: {headline}\n\nSummary: {summary or '(none)'}"}],
        )
    except (anthropic.APIStatusError, anthropic.APIConnectionError):
        return ""
    if response.stop_reason == "refusal":
        return ""
    return "".join(b.text for b in response.content if b.type == "text").strip()
