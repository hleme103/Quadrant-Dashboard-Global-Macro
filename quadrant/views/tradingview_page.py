"""TradingView widgets: advanced chart, market overview and S&P 500 heatmap."""

import streamlit as st
import streamlit.components.v1 as components

from quadrant import tradingview as tv
from quadrant import ui

SYMBOLS = {"S&P 500": "FOREXCOM:SPXUSD", "Nasdaq 100": "FOREXCOM:NSXUSD",
           "US 10Y yield (Fed)": "FRED:DGS10", "Dollar index": "CAPITALCOM:DXY",
           "Gold": "TVC:GOLD", "WTI crude": "TVC:USOIL", "EUR/USD": "FX:EURUSD",
           "USD/JPY": "FX:USDJPY", "VIX": "CAPITALCOM:VIX", "Bitcoin": "BITSTAMP:BTCUSD"}


def render() -> None:
    ui.section("Chart", "TradingView - change the symbol from the chart's search box too")
    choice = st.selectbox("Symbol", list(SYMBOLS), label_visibility="collapsed")
    html, height = tv.advanced_chart(SYMBOLS[choice], height=600)
    components.html(html, height=height)
    left, right = st.columns(2, gap="medium")
    with left:
        ui.section("Market overview")
        html, height = tv.market_overview(height=520)
        components.html(html, height=height)
    with right:
        ui.section("S&P 500 heatmap", "by sector and market cap")
        html, height = tv.stock_heatmap(height=520)
        components.html(html, height=height)
    ui.source("TradingView widgets - each symbol's prefix names its data provider "
              "(FRED = official Fed data; FOREXCOM / CAPITALCOM = broker CFD quotes)")


render()
