"""Equity-Treasury path (Mini-projects A and B)."""

import pandas as pd
import streamlit as st

from quadrant import charts
from quadrant import core
from course import mini_project_b as mpb
from quadrant import ui

WINDOWS = {"1M": pd.DateOffset(months=1), "3M": pd.DateOffset(months=3),
           "1Y": pd.DateOffset(years=1)}


def trailing_simple_return(closes: pd.Series, offset: pd.DateOffset) -> float:
    """(P_t / P_{t-k}) - 1, with P_{t-k} the last close on or before (latest date - offset)."""
    past = closes.loc[: closes.index[-1] - offset]
    return closes.iloc[-1] / past.iloc[-1] - 1


def render() -> None:
    # Mini-project A
    spx = core.load_spx()
    ui.section("S&P 500 monitor", f"^GSPC - last close on {spx.index[-1]:%Y-%m-%d} "
                                  "(Mini-project A: trailing simple returns)")
    cards = [ui.kpi_card("S&P 500", f"{spx.iloc[-1]:,.2f}", None, "latest level",
                         spx.iloc[-63:].tolist())]
    for label, offset in WINDOWS.items():
        r = trailing_simple_return(spx, offset)
        cards.append(ui.kpi_card(f"{label} return", f"{r * 100:+.2f}%", r, "simple return",
                                 spx.loc[spx.index[-1] - offset:].tolist()))
    ui.kpi_grid(cards)
    years = st.segmented_control("Period", [1, 3, 5, 10], default=1,
                                 format_func=lambda y: f"{y}Y", key="spx_period")
    core.plot(charts.price_chart(spx.loc[spx.index[-1] - pd.DateOffset(years=years or 1):]))
    ui.source("Yahoo Finance (^GSPC, S&P Dow Jones Indices) via yfinance")

    # Mini-project B
    ui.section("Equity-Treasury path", "Mini-project B: log returns, drawdowns, rolling metrics")
    source = st.radio("Data", ["Yahoo Finance futures ES=F / ZN=F (from 2000)",
                               "Course file es_zn_closes.csv (from 1994)"], horizontal=True)
    use_csv = source.startswith("Course")
    log_returns, cumulative, drawdowns = mpb.compute_paths(core.load_equity_treasury(use_csv))
    stats = mpb.summary_stats(log_returns, cumulative, drawdowns)
    ui.kpi_grid([
        ui.kpi_card(f"{name} - ann. return", f"{row['Ann. mean'] * 100:.2f}%", row["Ann. mean"],
                    f"vol {row['Ann. vol'] * 100:.1f}%", [],
                    f"max drawdown {row['Max drawdown'] * 100:.1f}%")
        for name, row in stats.iterrows()])
    core.plot(charts.cumulative_chart(cumulative))
    core.plot(charts.drawdown_chart(drawdowns))
    metric = st.segmented_control("Rolling metric (1y / 3y / 10y windows)",
                                  ["Return", "Volatility", "Correlation"], default="Correlation")
    core.plot(charts.rolling_chart(log_returns, {"Return": "return", "Volatility": "vol",
                                                 "Correlation": "corr"}[metric or "Correlation"]))
    ui.source("course file es_zn_closes.csv" if use_csv else
              "Yahoo Finance - CME E-mini S&P 500 (ES=F) and CBOT 10-Year T-Note (ZN=F) futures")


render()
