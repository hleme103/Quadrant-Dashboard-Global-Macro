"""Rates: US curve, slopes, real rates and inflation, central banks, global 10Y."""

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from quadrant import charts
from quadrant import core
from quadrant import macro as mc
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

    macro = core.load_macro()
    _fed_priced(macro)
    _curve_regime(macro)

    ui.section("Inflation and real yields", "what the market expects, and the real cost of money")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        fwd = macro[["T5YIFR", "T10YIE"]].dropna().iloc[-780:]
        fwd.columns = ["5y5y forward inflation", "10Y breakeven"]
        core.plot(charts.lines_chart(fwd, "Expected inflation (the Fed watches 5y5y)", unit="%",
                                     end_fmt=".2f", colors=[charts.ORANGE, charts.BLUE]))
    with c2:
        last = macro.index[-1]
        real_curves = {"Today": mc.real_curve_on(macro, last),
                       "1 month ago": mc.real_curve_on(macro, last - pd.DateOffset(months=1)),
                       "1 year ago": mc.real_curve_on(macro, last - pd.DateOffset(years=1))}
        fig = charts.yield_curve_chart(real_curves, {t: m for t, (_, m) in mc.REAL_CURVE.items()})
        fig.update_layout(title_text="US real yield curve (TIPS)")
        core.plot(fig)
    st.markdown('<div class="q-note">5y5y = inflation the market expects on average over the '
                'five years starting five years from now: it filters out the near-term noise '
                'and shows whether long-run inflation expectations stay anchored near 2%. '
                'Real yields = Treasury yields minus expected inflation.</div>',
                unsafe_allow_html=True)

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

    _credit(macro)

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

    ui.section("Positioning: Treasury and equity futures (COT)",
               "who is long or short, and how crowded it is")
    core.cot_block(("Rates", "Equities"), "rates", note=(
        "Careful with Treasuries: leveraged funds are structurally short futures because of "
        "the cash-futures basis trade (they hold the bonds and sell the futures), while "
        "asset managers are long. Read changes and extremes, not the sign alone."))


def _fed_priced(macro: pd.DataFrame) -> None:
    """Idea 1: number of 25 bp Fed moves the Treasury curve implies."""
    moves = mc.moves_priced(macro)
    last = moves.iloc[-1]
    ui.section("What the market prices for the Fed",
               "Treasury yields vs the Fed target midpoint, in 25 bp moves")

    def card(label, n, horizon):
        word = "hikes" if n > 0 else "cuts"
        prev = moves[horizon].loc[:moves.index[-1] - pd.DateOffset(months=1)].iloc[-1]
        return ui.kpi_card(label, f"{abs(n):.1f} {word}", n - prev,
                           f"{n - prev:+.1f} moves vs 1 month ago",
                           moves[horizon].iloc[-130:].tolist(),
                           f"{'+' if n > 0 else '-'}{abs(n) * 25:.0f} bp from {last['mid']:.2f}%",
                           asset_class="Rates")

    c1, c2 = st.columns([2, 3], gap="medium")
    with c1:
        ui.kpi_grid([card("Next 12 months (1Y yield)", last["12 months"], "12 months"),
                     card("Next 2 years (2Y yield)", last["2 years"], "2 years")])
        st.markdown('<div class="q-note">Rough reading: if the 1-year Treasury yields 0.5 pp '
                    'less than the Fed rate, the market expects about two 25 bp cuts within a '
                    'year. It ignores the term premium, so treat it as an order of magnitude; '
                    'fed funds futures give the exact path.</div>', unsafe_allow_html=True)
    with c2:
        hist = moves[["12 months", "2 years"]].iloc[-520:]
        core.plot(charts.lines_chart(hist, "Fed moves priced (+ hikes / - cuts)", yfmt=".1f",
                                     zero=True, end_fmt="+.1f"), key="fed-priced")
    ui.source("FRED - Fed target range (DFEDTARL/U), 1Y and 2Y Treasury yields (DGS1, DGS2)")


def _curve_regime(macro: pd.DataFrame) -> None:
    """Idea 8: bull/bear steepener/flattener over several windows."""
    ui.section("Yield-curve regime", "how the 2Y and 10Y moved together")
    cards = []
    for label, days in [("Last week", 5), ("Last month", 21), ("Last 3 months", 63)]:
        m = mc.curve_moves(macro, days)
        color = charts.CURVE_REGIME_COLORS[m["label"]]
        cards.append(
            f'<div class="q-score" style="border-top:3px solid {color}">'
            f'<div class="q-score-sub">{label}</div>'
            f'<div class="q-score-name" style="font-size:1.05rem">{m["label"]}</div>'
            f'<div class="q-score-prev">2Y {m["d2"]:+.0f} bp · 10Y {m["d10"]:+.0f} bp · '
            f'2s10s {m["slope"]:+.0f} bp</div></div>')
    st.markdown(f'<div class="q-stat-grid">{"".join(cards)}</div>', unsafe_allow_html=True)
    legend = " ".join(f"<b>{k}</b>: {v}." for k, v in mc.CURVE_REGIMES.items())
    st.markdown(f'<div class="q-note" style="margin-top:8px">Bull = yields fall (bond prices '
                f'rise), bear = yields rise. Steepener = the 10Y minus 2Y gap widens, flattener '
                f'= it narrows. {legend}</div>', unsafe_allow_html=True)
    with st.container(key="card-curve-ribbon"):
        core.plot(charts.category_ribbon(mc.curve_regime_history(macro, 21),
                                         charts.CURVE_REGIME_COLORS),
                  key="curve-ribbon", toolbar=False)
    ui.source("FRED - 2Y and 10Y Treasury yields; each day is labelled from the move over "
              "the previous month (21 trading days)")


def _credit(macro: pd.DataFrame) -> None:
    """Idea 4: corporate credit spreads."""
    ui.section("Credit spreads", "extra yield companies pay over Treasuries - a stress gauge")
    spreads = macro[["BAMLC0A0CM", "BAMLH0A0HYM2"]].dropna() * 100
    spreads.columns = ["Investment grade", "High yield"]
    cards = []
    for col in spreads.columns:
        s = spreads[col]
        prev = s.loc[:s.index[-1] - pd.DateOffset(months=1)].iloc[-1]
        pct = (s <= s.iloc[-1]).mean() * 100
        cards.append(ui.kpi_card(f"{col} spread", f"{s.iloc[-1]:.0f} bp", -(s.iloc[-1] - prev),
                                 f"{s.iloc[-1] - prev:+.0f} bp (1M)", s.iloc[-130:].tolist(),
                                 f"{pct:.0f}th percentile of 3 years", asset_class="Rates"))
    c1, c2 = st.columns([2, 3], gap="medium")
    with c1:
        ui.kpi_grid(cards)
        st.markdown('<div class="q-note">Narrow spreads = investors are relaxed about '
                    'defaults; spreads jumping = stress (2008, March 2020). High yield reacts '
                    'first. Blue here means spreads tightened.</div>', unsafe_allow_html=True)
    with c2:
        core.plot(charts.lines_chart(spreads, "Corporate bond spreads over Treasuries (bp)",
                                     yfmt=".0f", unit=" bp", end_fmt=".0f"), key="credit")
    ui.source("FRED - ICE BofA US Corporate and High Yield option-adjusted spreads "
              "(ICE limits FRED to the last 3 years)")


render()
