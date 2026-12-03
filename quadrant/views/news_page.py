"""News: the full feed with filters."""

from datetime import datetime

import streamlit as st

from quadrant import core
from quadrant import news as nw
from quadrant import ui


def render() -> None:
    ui.section("News", "ranked by importance, last 24 h first - refreshed every 10 minutes")
    c1, c2, c3, c4 = st.columns([1, 1.3, 2, 2], vertical_alignment="bottom")
    count = c1.selectbox("Dispatches", [8, 12, 24, 48], index=2)
    trusted_only = c2.toggle("Trusted sources only", value=True,
                             help="Reuters, Bloomberg, CNBC, FT, WSJ, MarketWatch, Barron's, "
                                  "The Economist, AP, Nikkei, Axios and national business press")
    categories = c3.multiselect("Categories", [c[0] for c in nw.CATEGORIES] +
                                [nw.DEFAULT_CATEGORY[0]], placeholder="All categories")
    query = c4.text_input("Search", placeholder="e.g. Fed, oil, China").strip().lower()
    if not nw.has_finnhub_key():
        st.warning("No FINNHUB_KEY in .env: showing generic placeholder headlines.")

    @st.fragment(run_every=600)
    def feed() -> None:
        items = core.load_news(100, trusted_only)
        if categories:
            items = [i for i in items if i["category"] in categories]
        if query:
            items = [i for i in items if query in f"{i['headline']} {i['summary']}".lower()]
        items = items[:count]
        st.caption(f"Updated {datetime.now():%H:%M} - {len(items)} shown")
        if not items:
            st.info("No dispatch matches these filters.")
        core.news_grid(items, key="feed")

    feed()
    ui.source("Finnhub general market news (publisher shown on each card)")


render()
