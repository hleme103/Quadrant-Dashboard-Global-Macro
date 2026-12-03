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

ROOT = Path(__file__).resolve().parent.parent  # project root
FINNHUB_URL = "https://finnhub.io/api/v1/news?category={category}&token={key}"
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
    # leading national business press, used by the world map's country feeds
    "globe and mail", "financial post", "handelsblatt", "les echos", "le monde",
    "il sole 24 ore", "expansión", "expansion", "el financiero", "valor", "economic times",
    "business standard", "livemint", "mint", "caixin", "south china morning post", "scmp",
    "yonhap", "korea herald", "japan times", "straits times", "business day",
    "australian financial review", "afr", "swissinfo", "neue zürcher", "nzz",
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


def is_trusted(source: str) -> bool:
    """Whole-word match against TRUSTED_SOURCES ("afr" must not match "South Africa")."""
    source = (source or "").lower()
    return any(re.search(rf"(?<![a-z]){re.escape(s)}(?![a-z])", source)
               for s in TRUSTED_SOURCES)


def importance(item: dict) -> int:
    text = f"{item.get('headline', '')} {item.get('summary', '')}".lower()
    score = 3 if is_trusted(item.get("source")) else 0
    hits = sum(1 for k in MACRO_KEYWORDS if re.search(rf"\b{re.escape(k)}", text))
    return score + min(hits, 5)


def _dedupe_key(headline: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", headline.lower()).strip()[:60]


# Pictograms drawn in a 100x100 box (white strokes), one per category.
_ICONS = {
    "Oil": '<path d="M50 8 C50 8 20 46 20 64 a30 30 0 0 0 60 0 C80 46 50 8 50 8z"/>'
           '<path d="M36 66 a14 14 0 0 0 14 14"/>',
    "Rates": '<path d="M10 34 L50 10 L90 34 Z"/><path d="M14 34 H86"/>'
             '<path d="M22 40 V76 M40 40 V76 M60 40 V76 M78 40 V76"/><path d="M10 84 H90"/>',
    "Volatility": '<path d="M6 60 L22 60 L30 30 L42 82 L54 18 L64 70 L72 48 L94 48"/>',
    "FX": '<path d="M14 36 H82 M68 22 L84 36 L68 50"/><path d="M86 66 H18 M32 52 L16 66 L32 80"/>',
    "Metals": '<path d="M8 82 L18 62 H46 L54 82 Z"/><path d="M46 82 L56 62 H84 L92 82 Z"/>'
              '<path d="M28 60 L38 40 H66 L74 60"/>',
    "Equities": '<path d="M10 88 H92"/><path d="M20 70 V82 M20 64 V58"/><rect x="16" y="64" width="8" height="10"/>'
                '<rect x="38" y="50" width="8" height="18"/><path d="M42 44 V50 M42 68 V76"/>'
                '<rect x="60" y="34" width="8" height="18"/><path d="M64 26 V34 M64 52 V60"/>'
                '<path d="M14 54 L42 38 L64 22 L88 12"/>',
    "Credit": '<path d="M50 8 L84 20 V48 C84 70 68 84 50 92 C32 84 16 70 16 48 V20 Z"/>'
              '<path d="M36 50 L46 60 L66 38"/>',
    "Global": '<circle cx="50" cy="50" r="40"/><ellipse cx="50" cy="50" rx="18" ry="40"/>'
              '<path d="M10 50 H90 M16 30 H84 M16 70 H84"/>',
    "Markets": '<path d="M10 88 H92 M10 88 V10"/><path d="M14 70 L34 52 L50 60 L70 32 L90 22"/>',
}


def placeholder_image(category: str, color: str) -> str:
    """Illustration for dispatches without a photo: category gradient + pictogram, as a data URI."""
    icon = _ICONS.get(category, _ICONS["Markets"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{color}"/><stop offset="1" stop-color="#0d0d0d"/>'
        '</linearGradient></defs>'
        '<rect width="640" height="360" fill="url(#g)"/>'
        '<g stroke="#ffffff" stroke-opacity="0.07" stroke-width="1">'
        + "".join(f'<path d="M0 {y} H640"/>' for y in range(40, 360, 40))
        + "</g>"
        '<g transform="translate(220 80) scale(2)" fill="none" stroke="#ffffff" '
        'stroke-opacity="0.9" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">'
        f"{icon}</g></svg>"
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def _is_logo(url: str) -> bool:
    return not url or "logo" in url.lower()


def inline_photo(url: str, max_bytes: int = 600_000) -> str | None:
    """Download an article photo server-side and return it as a data URI.

    Some publishers (CNBC) refuse to show their images when they are embedded in
    another site, so the browser cannot load the URL directly. Returns None on failure.
    """
    if not url or url.startswith("data:"):
        return url or None
    # CNBC serves resized images: ask for a card-sized one instead of 1920x1080
    url = re.sub(r"([?&])w=\d+&h=\d+", r"\1w=640&h=360", url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            kind = resp.headers.get_content_type()
            data = resp.read(max_bytes + 1)
    except Exception:
        return None
    if not kind.startswith("image/") or len(data) > max_bytes:
        return None
    return f"data:{kind};base64," + base64.b64encode(data).decode()


# --------------------------------------------------------------------------
# Feed
# --------------------------------------------------------------------------
def _fetch_finnhub(key: str, category: str = "general") -> list[dict]:
    """category: general | forex | crypto | merger (Finnhub market news)."""
    url = FINNHUB_URL.format(category=category, key=urllib.parse.quote(key))
    req = urllib.request.Request(url, headers={"User-Agent": "macro-desk-monitor"})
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


def news(count: int = 24, trusted_only: bool = False,
         categories: tuple[str, ...] = ("general",)) -> list[dict]:
    """Most important dispatches of the day: {headline, source, summary, datetime (ms), url,
    image, category, color, score}. With trusted_only, keep only recognised publishers
    (Reuters, Bloomberg, CNBC, FT, WSJ, MarketWatch...). Falls back to generic headlines
    without a key."""
    key = os.environ.get("FINNHUB_KEY")
    if not key:
        return fallback_feed(min(count, len(WORLD_POOL)))
    raw = []
    for category in categories:
        try:
            raw += _fetch_finnhub(key, category)
        except Exception:
            continue
    if not raw:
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
