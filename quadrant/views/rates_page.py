"""Rates: US curve, slopes, real rates and inflation, central banks, global 10Y."""

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from quadrant import charts
from quadrant import core
from quadrant import rates as rt
from quadrant import tradingview as tv
from quadrant import ui
from quadrant import world as wd


def _kpi_series(data: pd.DataFrame, sid: str, label: str, bp: bool = True,
                sub: str = "") -> str:
    s = data[sid].dropna()
    if s.empty:
        return ui.kpi_card(label, "n/a", None, "-", [])
    prev = s.loc[: s.index[-1] - pd.DateOffset(months=1)]
    chg = (s.iloc[-1] - prev.iloc[-1]) * 100 if not prev.empty else None
    return ui.kpi_card(label, f"{s.iloc[-1]:.2f}%", chg,
                       f"{chg:+.0f} bp (1M)" if chg is not None else "-",
                       s.loc[s.index[-1] - pd.DateOffset(months=6):].tolist(),
                       sub or f"as of {s.index[-1]:%d %b}")


def render() -> None:
    data = core.load_rates()
    banks = rt.central_bank_table(data)
    slopes = rt.slopes(data)
    cpi = rt.us_cpi_yoy(data)

    fed_low = data["DFEDTARL"].dropna().iloc[-1] if "DFEDTARL" in data else None
    fed = banks.set_index("bank").loc["Federal Reserve"]
    s2s10 = slopes["2s10s"]
    ui.section("Rates pulse", "US Treasuries, policy rates and inflation - 6-month trend")
    ui.kpi_grid([
        ui.kpi_card("Fed funds target", f"{fed_low:.2f}-{fed['rate']:.2f}%"
                    if fed_low is not None else f"{fed['rate']:.2f}%",
                    fed["last_move_bp"], f"last move {fed['last_move_bp']:+.0f} bp",
                    data["DFEDTARU"].dropna().iloc[-260:].tolist(),
                    f"on {pd.Timestamp(fed['last_move_date']):%d %b %Y}"),
        _kpi_series(data, "ECBDFR", "ECB deposit rate"),
        _kpi_series(data, "DGS2", "US 2Y"),
        _kpi_series(data, "DGS10", "US 10Y"),
        _kpi_series(data, "DGS30", "US 30Y"),
        ui.kpi_card("US 2s10s", f"{s2s10.iloc[-1]:+.0f} bp",
                    s2s10.iloc[-1] - s2s10.loc[:s2s10.index[-1] - pd.DateOffset(months=1)].iloc[-1],
                    f"{s2s10.iloc[-1] - s2s10.loc[:s2s10.index[-1] - pd.DateOffset(months=1)].iloc[-1]:+.0f} bp (1M)",
                    s2s10.iloc[-130:].tolist(), "10Y minus 2Y"),
        _kpi_series(data, "DFII10", "US 10Y real (TIPS)"),
        _kpi_series(data, "T10YIE", "10Y breakeven"),
        ui.kpi_card("US CPI y/y", f"{cpi.iloc[-1]:.1f}%", -(cpi.iloc[-1] - cpi.iloc[-2]),
                    f"{cpi.iloc[-1] - cpi.iloc[-2]:+.1f} pt vs prior month",
                    cpi.iloc[-24:].tolist(), f"{cpi.index[-1]:%b %Y}, NSA"),
    ])

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        last = data.index[-1]
        curves = {"Today": rt.curve_on(data, last),
                  "1 month ago": rt.curve_on(data, last - pd.DateOffset(months=1)),
                  "1 year ago": rt.curve_on(data, last - pd.DateOffset(years=1))}
        core.plot(charts.yield_curve_chart(curves, {t: m for t, (_, m) in rt.US_CURVE.items()}))
    with c2:
        years = st.segmented_control("Slope history", [1, 2, 5], default=2,
                                     format_func=lambda y: f"{y}Y", key="slope_years")
        window = slopes.loc[slopes.index[-1] - pd.DateOffset(years=years or 2):]
        core.plot(charts.lines_chart(window, "Curve slopes (bp)", yfmt=".0f", unit=" bp",
                                     zero=True, end_fmt="+.0f"))

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        real = data[["DGS10", "DFII10", "T10YIE"]].dropna().iloc[-520:]
        real.columns = ["10Y nominal", "10Y real (TIPS)", "10Y breakeven"]
        core.plot(charts.lines_chart(real, "10Y nominal = real yield + breakeven inflation",
                                     unit="%", end_fmt=".2f"))
    with c2:
        infl = pd.concat([cpi.rename("CPI y/y"),
                          data["T5YIE"].dropna().resample("MS").mean().rename("5Y breakeven")],
                         axis=1).loc[pd.Timestamp.today() - pd.DateOffset(years=4):]
        core.plot(charts.lines_chart(infl, "US inflation: realised vs expected", unit="%",
                                     end_fmt=".2f"))
    ui.source("FRED - US Treasury constant-maturity yields, TIPS real yields and breakevens "
              "(daily, one-day lag); BLS CPI (CPIAUCNS, monthly)")

    ui.section("Central banks", "policy rate and last move; meeting dates in the calendar")
    c1, c2 = st.columns([3, 2], gap="medium")
    with c1:
        view = banks.copy()
        view["move"] = view.apply(
            lambda r: ("-" if pd.isna(r["last_move_bp"]) else
                       f"{r['last_move_bp']:+.0f} bp" + (
                           f" on {pd.Timestamp(r['last_move_date']):%d %b %Y}"
                           if pd.notna(r["last_move_date"]) else " over 3M")), axis=1)
        view["as_of"] = pd.to_datetime(view["as_of"]).dt.strftime("%d %b %Y")
        st.dataframe(
            view[["bank", "ccy", "rate", "move", "as_of", "source"]].style.format(
                {"rate": "{:.2f}%"}),
            hide_index=True, use_container_width=True, height=36 * len(view) + 40,
            column_config={"bank": "Central bank", "ccy": "Ccy", "rate": "Rate",
                           "move": "Last move", "as_of": "As of", "source": "Series"})
        ui.source("FRED: Fed target range and ECB deposit rate (official), SONIA (Bank of "
                  "England), OECD overnight / 3-month rates as monthly proxies for the others")
    with c2:
        html, height = tv.economic_calendar(height=36 * len(view) + 40)
        components.html(html, height=height)
        ui.source("TradingView economic calendar - rate decisions and data releases")

    ui.section("10-year government yields", "US daily; others OECD monthly averages")
    table, _ = core.load_world()
    y10 = table.set_index("country")["y10_level"]
    core.plot(charts.hbar_chart(y10, "10Y yield by country", highlight="United States"))
    ui.source("FRED - US Treasury (DGS10) and OECD long-term interest rates (IRLTLT01)")


render()
