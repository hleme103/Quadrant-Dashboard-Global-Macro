"""Sources: where every number comes from."""

import pandas as pd
import streamlit as st

from quadrant import ui

ROWS = [
    ["Dashboard / Markets", "Indices, FX, commodities, crypto, VIX", "Yahoo Finance",
     "Exchange index levels, FX rates, front-month futures, crypto spot"],
    ["Dashboard / Rates", "US Treasury yields, 2s10s, 3m10y", "FRED (St. Louis Fed)",
     "Official constant-maturity yields, daily, one-day lag"],
    ["Rates", "Real yields and breakevens", "FRED", "TIPS yields (DFII5/10), breakevens (T5YIE/T10YIE)"],
    ["Rates", "US CPI", "FRED / BLS", "CPIAUCNS, not seasonally adjusted (never revised)"],
    ["Rates / FX", "Policy rates", "FRED",
     "Fed target range and ECB deposit rate (official); SONIA for the UK; OECD overnight "
     "or 3-month rates as monthly proxies elsewhere"],
    ["Rates / FX / Dashboard", "10Y yields outside the US", "FRED / OECD",
     "Long-term interest rates, monthly averages, 1-2 month lag"],
    ["Rates", "Meeting dates and data calendar", "TradingView economic calendar", "Widget"],
    ["Rates", "Fed moves priced", "FRED", "1Y and 2Y Treasury yields vs Fed target midpoint"],
    ["Rates", "Credit spreads", "FRED / ICE BofA",
     "IG and HY option-adjusted spreads (ICE limits FRED to 3 years)"],
    ["Rates", "5y5y inflation, real yield curve", "FRED", "T5YIFR, TIPS yields DFII5-30"],
    ["Rates / FX", "Positioning (COT)", "CFTC",
     "Traders in Financial Futures, futures only, weekly (Tuesday data, Friday release)"],
    ["FX", "Dollar index decomposition", "Yahoo Finance + ICE weights",
     "EUR 57.6%, JPY 13.6%, GBP 11.9%, CAD 9.1%, SEK 4.2%, CHF 3.6%"],
    ["Macro regime", "US economy scorecard", "FRED",
     "Payrolls, unemployment, jobless claims, core PCE, retail sales, industrial production"],
    ["FX", "Currency pairs", "Yahoo Finance", "e.g. EURJPY=X: price of 1 EUR in JPY"],
    ["News", "Market headlines", "Finnhub", "Publisher shown on each card (Reuters, CNBC...)"],
    ["News", "Country and currency headlines", "Google News search",
     "Only recognised publishers when 'Trusted sources only' is on"],
    ["News", "Note on a dispatch", "Claude (Anthropic)",
     "Optional, written from the headline and summary only"],
    ["Macro regime", "Asset prices", "Yahoo Finance",
     "^SP500TR, VFITX, ^IRX, GC=F, HG=F, ZW=F, CL=F, DX-Y.NYB"],
    ["Macro regime", "Growth and inflation first prints", "ALFRED / FRED",
     "BEA real GDP advance estimate (GDPC1) and BLS CPI (CPIAUCNS)"],
    ["Equity-Treasury", "S&P 500 and Treasury futures", "Yahoo Finance or course file",
     "^GSPC; ES=F and ZN=F; es_zn_closes.csv"],
    ["TradingView", "Live charts, ticker strip, heatmap", "TradingView widgets",
     "FRED = official Fed rates; FOREXCOM, CAPITALCOM, OANDA = broker CFD quotes; "
     "TVC = TradingView composite; FX = FXCM"],
]


def render() -> None:
    ui.section("Sources", "where every number comes from")
    st.dataframe(pd.DataFrame(ROWS, columns=["Page", "Data", "Source", "Details"]),
                 hide_index=True, use_container_width=True, height=36 * len(ROWS) + 40)
    st.caption("Information only, not investment advice.")


render()
