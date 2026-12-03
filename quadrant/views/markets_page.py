"""Markets: world equities, commodities and crypto, and the personal watchlist."""

import pandas as pd
import streamlit as st

from quadrant import charts
from quadrant import core
from quadrant import markets as mk
from quadrant import ui


def render() -> None:
    closes, perf = core.market()
    watchlist = mk.load_watchlist()

    ui.section("Equities", "world indices, emerging markets and implied volatility")
    core.perf_table(perf[perf["group"] == "Equities"])
    ui.section("Commodities & crypto", "front-month futures and spot crypto")
    core.perf_table(perf[perf["group"] == "Commodities & crypto"])
    ui.source("Yahoo Finance via yfinance - changes from the last close of each period")

    ui.section("My watchlist", "any Yahoo Finance ticker; alerts are set in the sidebar")
    labels = {t: f"{mk.name_of(t)} ({t})" for t in dict.fromkeys([*mk.UNIVERSE, *watchlist])}
    picked = st.multiselect("Watchlist", list(labels), default=watchlist,
                            format_func=labels.get, label_visibility="collapsed")
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    extra = c1.text_input("Add a ticker", placeholder="e.g. AAPL, MC.PA, ^HSI, TLT"
                          ).strip().upper()
    if c2.button("Add", use_container_width=True) and extra:
        if mk.ticker_exists(extra):
            mk.save_watchlist(list(dict.fromkeys([*picked, extra])))
            core.load_market.clear()
            st.rerun()
        else:
            st.error(f"Yahoo Finance has no data for {extra}.")
    if picked != watchlist:
        mk.save_watchlist(picked)
        st.rerun()

    wl = perf.set_index("ticker").reindex(picked).dropna(subset=["last"]).reset_index()
    prices, yields = wl[wl["unit"] == "%"], wl[wl["unit"] == "bp"]
    core.perf_table(prices)
    if not yields.empty:
        core.perf_table(yields)

    period = st.segmented_control("Comparison period", ["1M", "3M", "6M", "1Y", "2Y"],
                                  default="1Y", key="wl_period")
    months = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "2Y": 24}[period or "1Y"]
    cols = [t for t in prices["ticker"] if t in closes.columns]
    if cols:
        window = closes[cols].loc[closes.index[-1] - pd.DateOffset(months=months):]
        core.plot(charts.rebased_chart(window, {t: mk.name_of(t) for t in cols}))
    ui.source("Yahoo Finance; FRED for US yields. Saved in watchlist.json")


render()
