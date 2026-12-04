"""Shared pieces of the Quadrant app: cached data loaders and UI blocks used by
several pages (news cards and dialog, performance tables, country panel)."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from quadrant import charts
from quadrant import cot
from quadrant import fx
from quadrant import macro as mc
from course import growth_inflation_map as gim
from quadrant import markets as mk
from course import mini_project_b as mpb
from quadrant import news as nw
from quadrant import rates as rt
from quadrant import ui
from quadrant import world as wd

PLOTLY_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


def plot(fig, toolbar: bool = True, **kwargs) -> None:
    config = PLOTLY_CONFIG if toolbar else {"displayModeBar": False}
    st.plotly_chart(fig, use_container_width=True, config=config, **kwargs)


def time_ago(ms: int) -> str:
    minutes = int((datetime.now(timezone.utc).timestamp() * 1000 - ms) / 60000)
    if minutes < 60:
        return f"{max(minutes, 0)} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // 1440} d ago"


# --------------------------------------------------------------------------
# Cached loaders
# --------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def load_spx() -> pd.Series:
    """Mini-project A: ten years of ^GSPC daily closes."""
    data = yf.download("^GSPC", period="10y", interval="1d", auto_adjust=False, progress=False)
    close = data["Close"]
    if isinstance(close, pd.DataFrame):
        close = close["^GSPC"]
    return close.dropna()


@st.cache_data(ttl=900, show_spinner="Loading market data...")
def load_market(tickers: tuple[str, ...]) -> tuple[pd.DataFrame, pd.DataFrame]:
    closes = mk.load_closes(list(tickers))
    return closes, mk.performance(closes)


def market() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Universe + watchlist closes and performance."""
    tickers = tuple(dict.fromkeys([*mk.UNIVERSE, *mk.load_watchlist()]))
    return load_market(tickers)


@st.cache_data(ttl=3600, show_spinner=False)
def load_equity_treasury(use_csv: bool) -> pd.DataFrame:
    return mpb.load_prices(use_csv)


@st.cache_data(ttl=600, show_spinner=False)
def load_news(count: int, trusted_only: bool) -> list[dict]:
    return nw.news(count, trusted_only)


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def load_note(headline: str, summary: str) -> str:
    return nw.article_note(headline, summary)


@st.cache_data(ttl=24 * 3600, show_spinner=False, max_entries=300)
def card_image(url: str, category: str, color: str) -> str:
    """Article photo embedded in the page, or the category illustration if it fails."""
    return nw.inline_photo(url) or nw.placeholder_image(category, color)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading rates from FRED...")
def load_rates() -> pd.DataFrame:
    return rt.load_fred(rt.all_ids())


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def load_world_yields() -> pd.DataFrame:
    return wd.load_yields()


@st.cache_data(ttl=900, show_spinner="Loading country data...")
def load_world() -> tuple[pd.DataFrame, pd.DataFrame]:
    closes = mk.load_closes(wd.yahoo_tickers())
    return wd.country_table(mk.performance(closes), load_world_yields()), closes


@st.cache_data(ttl=900, show_spinner=False)
def load_country_feed(iso3: str, trusted_only: bool) -> list[dict]:
    return wd.country_feed(iso3, load_news(100, trusted_only), trusted_only)


@st.cache_data(ttl=900, show_spinner="Loading FX...")
def load_fx(pairs: tuple[str, ...]) -> pd.DataFrame:
    return fx.load_closes(list(pairs))


@st.cache_data(ttl=900, show_spinner=False)
def load_currency_news(code: str, trusted_only: bool = True) -> list[dict]:
    return fx.currency_news(code, load_news(100, trusted_only), trusted_only=trusted_only)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading macro data from FRED...")
def load_macro() -> pd.DataFrame:
    return mc.load()


@st.cache_data(ttl=12 * 3600, show_spinner="Loading CFTC positioning...")
def load_cot() -> pd.DataFrame:
    return cot.load()


def cot_block(groups: str | tuple[str, ...], key: str, note: str = "") -> None:
    """COT table for one or more asset groups + net-position history of the picked contract."""
    try:
        data = load_cot()
    except Exception as err:  # the CFTC site can be down: keep the page alive
        st.info(f"CFTC data unavailable right now ({err.__class__.__name__}).")
        return
    groups = (groups,) if isinstance(groups, str) else groups
    snap = pd.concat([cot.snapshot(data, g) for g in groups], ignore_index=True)
    if snap.empty:
        st.info("No CFTC data.")
        return
    rows = []
    for r in snap.to_dict("records"):
        pct = r["range_pct"]
        bar = (f'<div class="q-range"><div class="q-range-dot" style="left:{pct:.0f}%"></div>'
               f'</div><div class="q-range-lbl"><span>short</span><b>{pct:.0f}</b><span>long</span></div>')
        rows.append(
            f'<tr><td><b class="q-cot-name">{ui.esc(r["label"])}</b></td>'
            f'<td class="{ui.tone(r["lev_net"])}">{r["lev_net"]:+,.0f}</td>'
            f'<td class="{ui.tone(r["lev_pct_oi"])}">{r["lev_pct_oi"]:+.1f}%</td>'
            f'<td class="{ui.tone(r["lev_chg"])}">{r["lev_chg"]:+,.0f}</td>'
            f'<td class="q-range-cell">{bar}</td>'
            f'<td class="{ui.tone(r["am_net"])}">{r["am_net"]:+,.0f}</td></tr>')
    head = ("<tr><th>Contract</th><th>Leveraged funds net</th><th>% of open interest</th>"
            "<th>1-week change</th><th>Position in 3-year range</th>"
            "<th>Asset managers net</th></tr>")
    st.markdown(f'<div class="q-table-wrap"><table class="q-table">{head}{"".join(rows)}'
                f'</table></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="q-note">Week of {snap["date"].max():%d %b %Y} (positions as of '
                f'Tuesday, published Friday). Net = long minus short futures contracts. '
                f'The range dot shows where leveraged funds stand versus their own last 3 '
                f'years: near 0 = their biggest short, near 100 = their biggest long, a sign '
                f'of a crowded trade. {note}</div>', unsafe_allow_html=True)
    labels = dict(zip(snap["code"], snap["label"]))
    picked = st.pills("Contract", list(labels), default=list(labels)[0],
                      format_func=labels.get, key=f"cot-pick-{key}",
                      label_visibility="collapsed") or list(labels)[0]
    plot(charts.positioning_chart(data[data["code"] == picked], labels[picked]),
         key=f"cot-chart-{key}")
    ui.source("CFTC Commitments of Traders, Traders in Financial Futures (futures only), "
              "public API publicreporting.cftc.gov")


@st.cache_data(ttl=3600, show_spinner=False)
def load_map_b():
    return gim.run_map_b(offline=True, verbose=False)


def map_b_ready() -> bool:
    return (gim.DATA_DIR / "prices.csv").exists() and (gim.DATA_DIR / "releases.csv").exists()


ASSET_NAMES = {"spx_tr": "S&P 500 (total return)", "ust_tr": "US Treasuries (VFITX)",
               "gold": "Gold", "copper": "Copper", "wheat": "Wheat", "crude": "WTI crude",
               "dxy": "Dollar index"}


def regime_details() -> dict | None:
    """Everything behind the header badge: the two prints that set the regime, when it
    started, the previous regime, and the average excess returns seen in that regime."""
    if not map_b_ready():
        return None
    _, boxes, table, releases = load_map_b()
    labeled = boxes.dropna()
    if labeled.empty:
        return None
    box = labeled.iloc[-1]
    changes = labeled[labeled.ne(labeled.shift())]
    gdp = releases[releases["series"] == "gdp"].sort_values("release_date")
    cpi = releases[releases["series"] == "cpi"].sort_values("release_date")
    returns = table.loc[box].dropna().sort_values(ascending=False)
    return {
        "box": box,
        "since": changes.index[-1],
        "previous": changes.iloc[-2] if len(changes) > 1 else None,
        "gdp": (gdp.iloc[-1], gdp.iloc[-2]),
        "cpi": (cpi.iloc[-1], cpi.iloc[-2]),
        "returns": [(ASSET_NAMES.get(k, k), v) for k, v in returns.items()],
        "days": int((labeled == box).sum()),
        "share": float((labeled == box).mean()),
        "first": labeled.index[0],
        "last": labeled.index[-1],
    }


def current_regime() -> str | None:
    if not map_b_ready():
        return None
    boxes = load_map_b()[1].dropna()
    return boxes.iloc[-1] if not boxes.empty else None


def policy_rates() -> dict[str, float]:
    table = rt.central_bank_table(load_rates())
    return dict(zip(table["ccy"], table["rate"]))


def ten_year_by_currency() -> dict[str, float]:
    yields, us = load_world_yields(), load_rates()
    out = {}
    for code, (_, _, sid, _, _) in fx.CURRENCIES.items():
        if sid == "DGS10" and "DGS10" in us:
            out[code] = us["DGS10"].dropna().iloc[-1]
        elif sid and sid in yields:
            s = yields[sid].dropna()
            out[code] = s.iloc[-1] if not s.empty else np.nan
    return out


# --------------------------------------------------------------------------
# KPI cards from the market performance table
# --------------------------------------------------------------------------
def kpi_from_perf(perf: pd.DataFrame, ticker: str, label: str | None = None,
                  decimals: int = 2, asset_class: str | None = None) -> str:
    row = perf.set_index("ticker").loc[ticker] if ticker in set(perf["ticker"]) else None
    if row is None:
        return ui.kpi_card(label or ticker, "n/a", None, "-", [], asset_class=asset_class)
    unit = row["unit"]
    value = f"{row['last']:.2f}%" if unit == "bp" and "2s10s" not in ticker else (
        f"{row['last'] * 100:+.0f} bp" if "2s10s" in ticker else f"{row['last']:,.{decimals}f}")
    return ui.kpi_card(label or row["name"], value, row["1D"], ui.fmt_change(row["1D"], unit),
                       row["trend"], f"1M {ui.fmt_change(row['1M'], unit)}",
                       asset_class=asset_class)


# --------------------------------------------------------------------------
# Performance table (Markets, Watchlist)
# --------------------------------------------------------------------------
def perf_table(perf: pd.DataFrame, height: int | None = None) -> None:
    """Performance table with a 3-month sparkline; bp for yields, % otherwise."""
    if perf.empty:
        st.info("No data.")
        return
    bp = (perf["unit"] == "bp").all()
    cols = ["1D", "1W", "1M", "3M", "YTD", "1Y"]
    view = perf[["name", "last", *cols, "trend"]].copy()
    if not bp:
        view[cols] = view[cols] * 100
    order = {t: i for i, t in enumerate(mk.UNIVERSE)}
    view = view.loc[perf["ticker"].map(lambda t: order.get(t, len(order))).sort_values().index]

    def color(v):
        if pd.isna(v) or v == 0:
            return f"color:{ui.INK_2}"
        return f"color:{ui.UP}" if v > 0 else f"color:{ui.DOWN}"

    fmt = "{:+.0f} bp" if bp else "{:+.2f}%"
    formats = {c: (lambda v, f=fmt: "-" if pd.isna(v) else f.format(v)) for c in cols}
    formats["last"] = "{:.2f}%" if bp else (
        lambda v: f"{v:,.4f}" if abs(v) < 20 else f"{v:,.2f}")
    styled = view.style.map(color, subset=cols).format(formats)
    st.dataframe(styled, hide_index=True, use_container_width=True,
                 height=height or "content",
                 column_config={
                     "name": st.column_config.TextColumn("Asset", width="medium"),
                     "last": st.column_config.TextColumn("Last"),
                     "trend": st.column_config.LineChartColumn("3 months", width="small"),
                 })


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
        st.caption(f"Source: {item['source']}. Information only, not investment advice.")


def news_grid(items: list[dict], per_row: int = 4, key: str = "news") -> None:
    """Cards with photo or illustration, category pill, source and an Open button."""
    for start in range(0, len(items), per_row):
        cols = st.columns(per_row)
        for col, item in zip(cols, items[start:start + per_row]):
            with col:
                meta = item["source"] if item["fallback"] else \
                    f"{item['source']} - {time_ago(item['datetime'])}"
                st.markdown(f"""
<div class="news-card">
  <img src="{card_image(item['image'], item['category'], item['color'])}" alt="">
  <div class="news-body">
    <span class="news-pill" style="background:{item['color']}">{item['category'].upper()}</span>
    <div class="news-title">{ui.esc(item['headline'])}</div>
    <div class="news-meta">{ui.esc(meta)}</div>
  </div>
</div>""", unsafe_allow_html=True)
                if st.button("Open", key=f"{key}-{start}-{item['headline'][:40]}",
                             use_container_width=True):
                    open_article(item)


def headline_list(items: list[dict], key: str, thumbs: bool = True) -> None:
    """Compact list: thumbnail, category, headline (links to the publisher), source,
    and a quiet 'Open' that shows the dispatch with its note."""
    for i, item in enumerate(items):
        thumb = (f'<img src="{card_image(item["image"], item["category"], item["color"])}">'
                 if thumbs else "")
        title = ui.esc(item["headline"])
        if item["url"]:
            title = f'<a href="{ui.esc(item["url"])}" target="_blank">{title}</a>'
        c1, c2 = st.columns([12, 1], vertical_alignment="center")
        c1.markdown(f"""
<div class="q-headline">{thumb}<div>
  <span class="news-pill" style="background:{item['color']}">{item['category'].upper()}</span>
  <div class="q-headline-title">{title}</div>
  <div class="news-meta">{ui.esc(item['source'])} · {time_ago(item['datetime'])}</div>
</div></div>""", unsafe_allow_html=True)
        if c2.button("", key=f"{key}-{i}", type="tertiary", icon=":material/open_in_full:",
                     help="Summary and why it matters"):
            open_article(item)


# --------------------------------------------------------------------------
# Country panel (Dashboard map)
# --------------------------------------------------------------------------
def country_panel(iso: str, world_table: pd.DataFrame, world_closes: pd.DataFrame) -> None:
    row = world_table.set_index("iso3").loc[iso]
    name, idx, idx_name, fx_tk, _, _, _ = wd.COUNTRIES[iso]
    idx_series = world_closes[idx].dropna() if idx in world_closes else pd.Series(dtype=float)
    cards = []
    if not idx_series.empty:
        cards.append(ui.kpi_card(idx_name, f"{idx_series.iloc[-1]:,.2f}", row["eq_1D"],
                                 f"{row['eq_1D'] * 100:+.2f}% today",
                                 idx_series.iloc[-63:].tolist(),
                                 f"YTD {row['eq_YTD'] * 100:+.2f}%"))
    if fx_tk:
        fx_series = world_closes[fx_tk].dropna()
        cards.append(ui.kpi_card(wd.fx_label(fx_tk), f"{row['fx_last']:,.4f}", row["fx_1M"],
                                 f"local ccy {row['fx_1M'] * 100:+.2f}% vs USD (1M)",
                                 fx_series.iloc[-63:].tolist(),
                                 f"YTD {row['fx_YTD'] * 100:+.2f}% vs USD"))
    else:
        cards.append(ui.kpi_card("US dollar", "Reserve ccy", None, "base currency", []))
    if pd.notna(row["y10_level"]):
        chg = row.get("y10_chg_1M", np.nan)
        cards.append(ui.kpi_card(f"10Y yield ({row['y10_freq']})", f"{row['y10_level']:.2f}%",
                                 -chg if pd.notna(chg) else None,
                                 f"{chg:+.0f} bp (1M)" if pd.notna(chg) else "-", [],
                                 f"as of {pd.Timestamp(row['y10_date']):%b %Y}"))
    else:
        cards.append(ui.kpi_card("10Y yield", "n/a", None, "no free source", []))
    ui.kpi_grid(cards)
