"""Global macro desk monitor.

Mini-project A: S&P 500 level and trailing simple returns.
Mini-project B: equity-Treasury path (cumulative log returns, drawdowns, rolling metrics).
Mini-project C: growth-inflation Map B (regime of the day, mean excess returns by box).
Plus: market news (Finnhub, Claude note) and TradingView widgets.

Run with:  uv run streamlit run app.py
"""

from datetime import datetime, timezone

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

import charts
import growth_inflation_map as gim
import mini_project_b as mpb
import news as nw
import tradingview as tv

st.set_page_config(page_title="Global macro desk", page_icon="📈", layout="wide")

TICKER = "^GSPC"
WINDOWS = {"1M": pd.DateOffset(months=1), "3M": pd.DateOffset(months=3),
           "1Y": pd.DateOffset(years=1)}
PLOTLY_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}

st.markdown("""
<style>
.block-container {padding-top: 1.2rem; max-width: 1400px;}
[data-testid="stMetric"] {background:#1a1a19; border:1px solid rgba(255,255,255,0.08);
  border-radius:10px; padding:12px 16px;}
.source {color:#898781; font-size:0.78rem; margin-top:-0.4rem;}
.news-card {background:#1a1a19; border:1px solid rgba(255,255,255,0.08); border-radius:12px;
  overflow:hidden; height:100%;}
.news-card img {width:100%; height:150px; object-fit:cover; display:block;}
.news-body {padding:10px 14px 4px 14px;}
.news-pill {display:inline-block; font-size:0.7rem; font-weight:700; letter-spacing:.04em;
  padding:2px 8px; border-radius:999px; color:#fff; margin-bottom:6px;}
.news-title {color:#f0efec; font-weight:600; font-size:0.95rem; line-height:1.3;
  min-height:3.8em;}
.news-meta {color:#898781; font-size:0.75rem; margin-top:6px;}
</style>
""", unsafe_allow_html=True)


def source_note(text: str) -> None:
    st.markdown(f'<div class="source">Source: {text}</div>', unsafe_allow_html=True)


def plot(fig) -> None:
    st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG)


# --------------------------------------------------------------------------
# Data loaders (cached)
# --------------------------------------------------------------------------
@st.cache_data(ttl=3600)
def load_closes(ticker: str) -> pd.Series:
    data = yf.download(ticker, period="10y", interval="1d", auto_adjust=False, progress=False)
    close = data["Close"]
    if isinstance(close, pd.DataFrame):
        close = close[ticker]
    return close.dropna()


@st.cache_data(ttl=3600)
def load_equity_treasury(use_csv: bool) -> pd.DataFrame:
    return mpb.load_prices(use_csv)


@st.cache_data(ttl=600)
def load_news(count: int, trusted_only: bool) -> list[dict]:
    return nw.news(count, trusted_only)


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def load_note(headline: str, summary: str) -> str:
    return nw.article_note(headline, summary)


def trailing_simple_return(closes: pd.Series, offset: pd.DateOffset) -> float:
    """(P_t / P_{t-k}) - 1, with P_{t-k} the last close on or before (latest date - offset)."""
    past = closes.loc[: closes.index[-1] - offset]
    return closes.iloc[-1] / past.iloc[-1] - 1


def time_ago(ms: int) -> str:
    minutes = int((datetime.now(timezone.utc).timestamp() * 1000 - ms) / 60000)
    if minutes < 60:
        return f"{max(minutes, 0)} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // 1440} d ago"


# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.title("Global macro desk monitor")
html, height = tv.ticker_tape()
components.html(html, height=height)

tab_overview, tab_path, tab_regime, tab_news, tab_tv, tab_sources = st.tabs(
    ["Overview", "Equity-Treasury", "Macro regime", "News", "TradingView", "Sources"])

# --------------------------------------------------------------------------
# Overview (Mini-project A)
# --------------------------------------------------------------------------
with tab_overview:
    closes = load_closes(TICKER)
    st.caption(f"S&P 500 ({TICKER}) - last close on {closes.index[-1]:%Y-%m-%d}")
    cols = st.columns(4)
    cols[0].metric("S&P 500", f"{closes.iloc[-1]:,.2f}")
    for col, (label, offset) in zip(cols[1:], WINDOWS.items()):
        col.metric(f"{label} return", f"{trailing_simple_return(closes, offset):+.2%}")

    left, right = st.columns([3, 2])
    with left:
        years = st.segmented_control("Period", [1, 3, 5, 10], default=1,
                                     format_func=lambda y: f"{y}Y", key="price_period")
        window = closes.loc[closes.index[-1] - pd.DateOffset(years=years or 1):]
        plot(charts.price_chart(window))
        source_note("Yahoo Finance (^GSPC, S&P Dow Jones Indices) via yfinance - daily closes")
    with right:
        html, height = tv.market_overview(height=430)
        components.html(html, height=height)
        source_note("TradingView widget - live quotes from the providers in each symbol prefix")

# --------------------------------------------------------------------------
# Equity-Treasury path (Mini-project B)
# --------------------------------------------------------------------------
with tab_path:
    source = st.radio("Data", ["Yahoo Finance futures ES=F / ZN=F (from 2000)",
                               "Course file es_zn_closes.csv (from 1994)"], horizontal=True)
    use_csv = source.startswith("Course")
    prices = load_equity_treasury(use_csv)
    log_returns, cumulative, drawdowns = mpb.compute_paths(prices)

    stats = mpb.summary_stats(log_returns, cumulative, drawdowns)
    cols = st.columns(4)
    cols[0].metric("S&P 500 - ann. return", f"{stats.loc['S&P 500', 'Ann. mean']:.2%}")
    cols[1].metric("S&P 500 - ann. vol", f"{stats.loc['S&P 500', 'Ann. vol']:.1%}")
    cols[2].metric("Treasuries - ann. return", f"{stats.loc['US Treasuries', 'Ann. mean']:.2%}")
    cols[3].metric("Treasuries - ann. vol", f"{stats.loc['US Treasuries', 'Ann. vol']:.1%}")
    st.caption(
        f"Max drawdown: S&P 500 {stats.loc['S&P 500', 'Max drawdown']:.1%}, Treasuries "
        f"{stats.loc['US Treasuries', 'Max drawdown']:.1%}. Cumulative log return: S&P 500 "
        f"{stats.loc['S&P 500', 'Cumulative log return']:.2f}, Treasuries "
        f"{stats.loc['US Treasuries', 'Cumulative log return']:.2f}. "
        "Annualised: mean x 252, vol x sqrt(252).")

    plot(charts.cumulative_chart(cumulative))
    plot(charts.drawdown_chart(drawdowns))
    metric = st.segmented_control("Rolling metric (1y / 3y / 10y windows)",
                                  ["Return", "Volatility", "Correlation"], default="Correlation")
    plot(charts.rolling_chart(log_returns, {"Return": "return", "Volatility": "vol",
                                            "Correlation": "corr"}[metric or "Correlation"]))
    source_note("course file es_zn_closes.csv (provided in class)" if use_csv else
                "Yahoo Finance via yfinance - CME E-mini S&P 500 (ES=F) and CBOT 10-Year "
                "T-Note (ZN=F) front-month futures, daily settlement")
    st.caption(f"{len(log_returns)} daily log returns, "
               f"{log_returns.index[0]:%Y-%m-%d} -> {log_returns.index[-1]:%Y-%m-%d}")

# --------------------------------------------------------------------------
# Macro regime (Mini-project C)
# --------------------------------------------------------------------------
with tab_regime:
    st.caption("Map B: versus the previous first print, did growth (real GDP, advance "
               "estimate) and inflation (CPI y/y) move up or down? A print labels days "
               "from the next trading day.")
    has_cache = (gim.DATA_DIR / "prices.csv").exists() and (gim.DATA_DIR / "releases.csv").exists()
    if st.button("Download / refresh macro data (2-3 min)"):
        with st.spinner("Downloading prices (Yahoo Finance) and first prints (ALFRED)..."):
            try:
                gim.download_all(offline=False)
                has_cache = True
            except Exception as err:
                st.error(f"Download failed: {err}")

    if not has_cache:
        st.info("No macro data yet: click the button above to download it.")
    else:
        map_returns, map_boxes, map_table, releases = gim.run_map_b(offline=True, verbose=False)
        labeled = map_boxes.dropna()
        latest_box = labeled.iloc[-1]
        gdp = releases[releases["series"] == "gdp"]
        cpi = releases[releases["series"] == "cpi"]

        cols = st.columns(3)
        cols[0].metric("Regime today", latest_box)
        cols[1].metric(
            f"Real GDP growth {gdp.iloc[-1]['period']:%Y}Q{gdp.iloc[-1]['period'].quarter}",
            f"{gdp.iloc[-1]['value']:.1f}%",
            f"{gdp.iloc[-1]['value'] - gdp.iloc[-2]['value']:+.1f} pts vs previous print")
        cols[2].metric(
            f"CPI y/y {cpi.iloc[-1]['period']:%b %Y}", f"{cpi.iloc[-1]['value']:.1f}%",
            f"{cpi.iloc[-1]['value'] - cpi.iloc[-2]['value']:+.1f} pts vs previous print",
            delta_color="inverse")
        st.write(f"**{latest_box}**: {gim.BOX_MEANING[latest_box]}.")

        plot(charts.excess_heatmap(map_table))
        share = labeled.value_counts(normalize=True).reindex(gim.BOXES)
        st.caption(f"{len(labeled)} labeled days, {labeled.index[0]:%Y-%m-%d} -> "
                   f"{labeled.index[-1]:%Y-%m-%d}. Share of days: "
                   + ", ".join(f"{b} {p:.0%}" for b, p in share.items()))
        plot(charts.map_b_timeline(map_boxes))
        source_note("Yahoo Finance via yfinance (assets) and ALFRED / FRED, Federal Reserve "
                    "Bank of St. Louis (first prints of BEA real GDP and BLS CPI)")

# --------------------------------------------------------------------------
# News
# --------------------------------------------------------------------------
@st.dialog("News", width="large")
def open_article(item: dict) -> None:
    st.markdown(f'<span class="news-pill" style="background:{item["color"]}">'
                f'{item["category"].upper()}</span>', unsafe_allow_html=True)
    st.subheader(item["headline"])
    if not item["fallback"]:
        st.caption(f'{item["source"]} - {time_ago(item["datetime"])}')
    if item["summary"]:
        st.write(item["summary"])
    st.markdown("**Why it matters**")
    placeholder = st.empty()
    placeholder.write(nw.CATEGORY_CONTEXT[item["category"]])
    if nw.has_claude_key() and not item["fallback"]:
        with st.spinner("Writing a note with Claude..."):
            note = load_note(item["headline"], item["summary"])
        if note:
            placeholder.write(note)
            st.caption("Note written by Claude from the headline and summary only.")
    if item["url"]:
        st.link_button(f"Read the original on {item['source']}", item["url"])
    if item["fallback"]:
        st.caption("Placeholder headline: add FINNHUB_KEY to .env for live news.")
    else:
        st.caption(f"Source: {item['source']} via Finnhub. Information only, "
                   "not investment advice.")


with tab_news:
    c1, c2, c3 = st.columns([1, 1, 2])
    count = c1.selectbox("Dispatches", [8, 12, 24], index=1)
    trusted_only = c2.toggle("Trusted sources only", value=True,
                             help="Reuters, Bloomberg, CNBC, FT, WSJ, MarketWatch, Barron's, "
                                  "The Economist, AP, Nikkei, Axios")
    if not nw.has_finnhub_key():
        st.warning("No FINNHUB_KEY in .env: showing generic placeholder headlines.")

    @st.fragment(run_every=600)  # reload the feed every 10 minutes
    def news_grid() -> None:
        items = load_news(max(count * 3, 24), trusted_only)[:count]
        st.caption(f"Updated {datetime.now():%H:%M} - ranked by importance, last 24 h first")
        for start in range(0, len(items), 4):
            cols = st.columns(4)
            for col, item in zip(cols, items[start:start + 4]):
                with col:
                    st.markdown(f"""
<div class="news-card">
  <img src="{item['image']}" alt="">
  <div class="news-body">
    <span class="news-pill" style="background:{item['color']}">{item['category'].upper()}</span>
    <div class="news-title">{item['headline']}</div>
    <div class="news-meta">{item['source'] if item['fallback'] else f"{item['source']} - {time_ago(item['datetime'])}"}</div>
  </div>
</div>""", unsafe_allow_html=True)
                    if st.button("Open", key=f"news-{start}-{item['headline'][:40]}",
                                 use_container_width=True):
                        open_article(item)

    news_grid()
    source_note("Finnhub general market news (publisher shown on each card)")

# --------------------------------------------------------------------------
# TradingView
# --------------------------------------------------------------------------
with tab_tv:
    symbols = {"S&P 500": "FOREXCOM:SPXUSD", "Nasdaq 100": "FOREXCOM:NSXUSD",
               "US 10Y yield (Fed)": "FRED:DGS10", "Dollar index": "CAPITALCOM:DXY",
               "Gold": "TVC:GOLD", "WTI crude": "TVC:USOIL", "EUR/USD": "FX:EURUSD",
               "VIX": "CAPITALCOM:VIX"}
    choice = st.selectbox("Chart", list(symbols))
    html, height = tv.advanced_chart(symbols[choice], height=560)
    components.html(html, height=height)
    left, right = st.columns(2)
    with left:
        st.subheader("Economic calendar")
        html, height = tv.economic_calendar(height=520)
        components.html(html, height=height)
    with right:
        st.subheader("S&P 500 heatmap")
        html, height = tv.stock_heatmap(height=520)
        components.html(html, height=height)
    source_note("TradingView widgets - each symbol's prefix names its data provider")

# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------
with tab_sources:
    st.subheader("Where every number comes from")
    st.dataframe(pd.DataFrame([
        ["Overview", "S&P 500 level and 1M/3M/1Y returns", "Yahoo Finance (^GSPC)",
         "Official index level from S&P Dow Jones Indices, relayed by Yahoo"],
        ["Equity-Treasury", "Equity and Treasury prices", "Yahoo Finance (ES=F, ZN=F)",
         "CME / CBOT front-month futures, relayed by Yahoo"],
        ["Equity-Treasury", "Long history (option)", "es_zn_closes.csv",
         "Course file provided in class"],
        ["Macro regime", "Asset prices", "Yahoo Finance",
         "^SP500TR, VFITX, ^IRX, GC=F, HG=F, ZW=F, CL=F, DX-Y.NYB"],
        ["Macro regime", "Growth and inflation first prints", "ALFRED / FRED (St. Louis Fed)",
         "Official BEA real GDP (GDPC1) and BLS CPI (CPIAUCNS)"],
        ["News", "Market headlines", "Finnhub",
         "Aggregator; the publisher (Reuters, CNBC...) is shown on each card"],
        ["News", "Note on a dispatch", "Claude (Anthropic)",
         "Written from the headline and summary only; optional"],
        ["TradingView", "Live charts, ticker strip, calendar, heatmap", "TradingView widgets",
         "Provider in the symbol prefix: FRED = official Fed rates (1-day lag); FOREXCOM, "
         "CAPITALCOM, OANDA = broker CFD quotes tracking the market; TVC = TradingView "
         "composite; FX = FXCM"],
    ], columns=["Tab", "Data", "Source", "Details"]), hide_index=True, use_container_width=True)
