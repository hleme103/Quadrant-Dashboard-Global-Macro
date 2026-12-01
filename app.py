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
import markets as mk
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


@st.cache_data(ttl=900, show_spinner="Loading market data...")
def load_market(tickers: tuple[str, ...]) -> tuple[pd.DataFrame, pd.DataFrame]:
    closes = mk.load_closes(list(tickers))
    return closes, mk.performance(closes)


@st.cache_data(ttl=3600)
def load_map_b():
    return gim.run_map_b(offline=True, verbose=False)


def map_b_ready() -> bool:
    return (gim.DATA_DIR / "prices.csv").exists() and (gim.DATA_DIR / "releases.csv").exists()


def perf_table(perf: pd.DataFrame) -> None:
    """Performance table with a 3-month sparkline; bp for yields, % otherwise."""
    if perf.empty:
        st.info("No data.")
        return
    bp = (perf["unit"] == "bp").all()
    cols = ["1D", "1W", "1M", "3M", "YTD", "1Y"]
    view = perf[["name", "last", *cols, "trend"]].copy()
    if not bp:
        view[cols] = view[cols] * 100

    def color(v):
        if pd.isna(v) or v == 0:
            return "color:#c3c2b7"
        return "color:#3987e5" if v > 0 else "color:#e66767"

    order = {t: i for i, t in enumerate(mk.UNIVERSE)}
    view = view.loc[perf["ticker"].map(lambda t: order.get(t, len(order))).sort_values().index]
    fmt = "{:+.0f} bp" if bp else "{:+.2f}%"
    formats = {c: (lambda v, f=fmt: "-" if pd.isna(v) else f.format(v)) for c in cols}
    formats["last"] = "{:.2f}%" if bp else (
        lambda v: f"{v:,.4f}" if abs(v) < 20 else f"{v:,.2f}")
    styled = view.style.map(color, subset=cols).format(formats)
    st.dataframe(
        styled, hide_index=True, use_container_width=True,
        column_config={
            "name": st.column_config.TextColumn("Asset", width="medium"),
            "last": st.column_config.TextColumn("Last"),
            "trend": st.column_config.LineChartColumn("3 months", width="small"),
        })


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def load_note(headline: str, summary: str) -> str:
    return nw.article_note(headline, summary)


@st.cache_data(ttl=24 * 3600, show_spinner=False, max_entries=200)
def card_image(url: str, category: str, color: str) -> str:
    """Article photo embedded in the page, or the category illustration if it fails."""
    return nw.inline_photo(url) or nw.placeholder_image(category, color)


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

watchlist = mk.load_watchlist()
all_tickers = tuple(dict.fromkeys([*mk.UNIVERSE, *watchlist]))
market_closes, market_perf = load_market(all_tickers)

# --------------------------------------------------------------------------
# Alerts: banner on top, rules managed in the sidebar
# --------------------------------------------------------------------------
rules = mk.load_alerts()
triggered = mk.check_alerts(rules, market_perf)
if map_b_ready():
    regime_msg = mk.regime_change(load_map_b()[1])
    if regime_msg:
        triggered.append(regime_msg)
for msg in triggered:
    st.warning(msg, icon="🔔")

with st.sidebar:
    st.header("🔔 Alerts")
    st.caption("Checked each time the page loads. A Map B regime change in the last 7 "
               "days is always flagged.")
    choices = {f"{mk.name_of(t)} ({t})": t for t in all_tickers}
    with st.form("new_alert", clear_on_submit=True):
        label = st.selectbox("Asset", list(choices))
        kind = st.selectbox("Condition", ["above", "below", "move"],
                            format_func={"above": "Price/level above",
                                         "below": "Price/level below",
                                         "move": "Daily move at least (% or bp)"}.get)
        value = st.number_input("Value", value=0.0, step=1.0, format="%.2f")
        if st.form_submit_button("Add alert", use_container_width=True):
            rules.append({"ticker": choices[label], "kind": kind, "value": value})
            mk.save_alerts(rules)
            st.rerun()
    for i, rule in enumerate(rules):
        c1, c2 = st.columns([5, 1])
        sign = {"above": ">=", "below": "<=", "move": "|1D| >="}[rule["kind"]]
        c1.write(f"{mk.name_of(rule['ticker'])} {sign} {rule['value']:g}")
        if c2.button("✕", key=f"del-alert-{i}", help="Delete this alert"):
            rules.pop(i)
            mk.save_alerts(rules)
            st.rerun()
    if not rules:
        st.caption("No alert yet.")

(tab_overview, tab_markets, tab_watch, tab_path, tab_regime, tab_news, tab_tv,
 tab_sources) = st.tabs(["Overview", "Markets", "Watchlist", "Equity-Treasury",
                         "Macro regime", "News", "TradingView", "Sources"])

# --------------------------------------------------------------------------
# Markets: cross-asset table by group
# --------------------------------------------------------------------------
with tab_markets:
    for group in mk.GROUPS:
        st.subheader(group)
        perf_table(market_perf[market_perf["group"] == group])
        if group == "Rates":
            source_note("FRED (official daily US Treasury constant-maturity yields, "
                        "one-day lag) - changes in basis points")
    source_note("Yahoo Finance via yfinance (indices, FX, futures, crypto) - "
                "changes in % from the last close of each period")

# --------------------------------------------------------------------------
# Watchlist
# --------------------------------------------------------------------------
with tab_watch:
    universe_labels = {t: f"{mk.name_of(t)} ({t})" for t in all_tickers}
    picked = st.multiselect("My watchlist", list(universe_labels), default=watchlist,
                            format_func=universe_labels.get)
    c1, c2 = st.columns([3, 1])
    extra = c1.text_input("Add any Yahoo Finance ticker (e.g. AAPL, MC.PA, ^HSI, TLT)",
                          placeholder="Ticker").strip().upper()
    c2.write("")
    if c2.button("Add", use_container_width=True) and extra:
        if mk.ticker_exists(extra):
            picked = [*picked, extra]
            mk.save_watchlist(list(dict.fromkeys(picked)))
            load_market.clear()
            st.rerun()
        else:
            st.error(f"Yahoo Finance has no data for {extra}.")
    if picked != watchlist:
        mk.save_watchlist(picked)
        st.rerun()

    wl_perf = market_perf.set_index("ticker").reindex(picked).dropna(subset=["last"])
    wl_perf = wl_perf.reset_index()
    prices_part = wl_perf[wl_perf["unit"] == "%"]
    yields_part = wl_perf[wl_perf["unit"] == "bp"]
    perf_table(prices_part)
    if not yields_part.empty:
        perf_table(yields_part)

    period = st.segmented_control("Comparison period", ["1M", "3M", "6M", "1Y", "2Y"],
                                  default="1Y", key="wl_period")
    months = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "2Y": 24}[period or "1Y"]
    price_cols = [t for t in prices_part["ticker"] if t in market_closes.columns]
    window = market_closes[price_cols].loc[
        market_closes.index[-1] - pd.DateOffset(months=months):]
    if price_cols:
        plot(charts.rebased_chart(window, {t: mk.name_of(t) for t in price_cols}))
        if len(price_cols) > 8:
            st.caption("The chart shows the first 8 assets of the watchlist.")
    source_note("Yahoo Finance via yfinance; FRED for US yields. Saved in watchlist.json")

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
    if st.button("Download / refresh macro data (2-3 min)"):
        with st.spinner("Downloading prices (Yahoo Finance) and first prints (ALFRED)..."):
            try:
                gim.download_all(offline=False)
                load_map_b.clear()
            except Exception as err:
                st.error(f"Download failed: {err}")

    if not map_b_ready():
        st.info("No macro data yet: click the button above to download it.")
    else:
        map_returns, map_boxes, map_table, releases = load_map_b()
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
    c1, c2, c3, c4 = st.columns([1, 1.2, 2, 2])
    count = c1.selectbox("Dispatches", [8, 12, 24], index=1)
    trusted_only = c2.toggle("Trusted sources only", value=True,
                             help="Reuters, Bloomberg, CNBC, FT, WSJ, MarketWatch, Barron's, "
                                  "The Economist, AP, Nikkei, Axios")
    all_categories = [c[0] for c in nw.CATEGORIES] + [nw.DEFAULT_CATEGORY[0]]
    categories = c3.multiselect("Categories", all_categories, placeholder="All categories")
    query = c4.text_input("Search", placeholder="e.g. Fed, oil, China").strip().lower()
    if not nw.has_finnhub_key():
        st.warning("No FINNHUB_KEY in .env: showing generic placeholder headlines.")

    @st.fragment(run_every=600)  # reload the feed every 10 minutes
    def news_grid() -> None:
        items = load_news(100, trusted_only)
        if categories:
            items = [i for i in items if i["category"] in categories]
        if query:
            items = [i for i in items
                     if query in f"{i['headline']} {i['summary']}".lower()]
        items = items[:count]
        st.caption(f"Updated {datetime.now():%H:%M} - ranked by importance, last 24 h first"
                   f" - {len(items)} shown")
        if not items:
            st.info("No dispatch matches these filters.")
        for start in range(0, len(items), 4):
            cols = st.columns(4)
            for col, item in zip(cols, items[start:start + 4]):
                with col:
                    st.markdown(f"""
<div class="news-card">
  <img src="{card_image(item['image'], item['category'], item['color'])}" alt="">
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
        ["Markets / Watchlist", "Indices, FX, commodities, crypto", "Yahoo Finance",
         "Exchange index levels, FX rates, front-month futures, crypto spot"],
        ["Markets / Watchlist", "US 2Y / 10Y / 30Y yields, 2s10s", "FRED (St. Louis Fed)",
         "Official US Treasury constant-maturity yields, one-day lag"],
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
