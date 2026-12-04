"""FX: my pairs table (click a row), pair detail with rates of both sides and news,
carry vs performance."""

import numpy as np
import pandas as pd
import streamlit as st

from quadrant import charts
from quadrant import core
from quadrant import fx
from quadrant import macro as mc
from quadrant import rates as rt
from quadrant import ui

USD_PAIRS = {  # currency -> pair vs USD as quoted by the market
    "EUR": "EURUSD", "JPY": "USDJPY", "GBP": "GBPUSD", "CHF": "USDCHF", "CAD": "USDCAD",
    "AUD": "AUDUSD", "NZD": "NZDUSD", "SEK": "USDSEK", "NOK": "USDNOK", "CNY": "USDCNY",
    "MXN": "USDMXN", "BRL": "USDBRL", "INR": "USDINR", "KRW": "USDKRW", "ZAR": "USDZAR",
    "TRY": "USDTRY",
}


def _rate_box(code: str, policy: dict, ten: dict, banks: pd.DataFrame) -> str:
    name, flag, *_ = fx.CURRENCIES[code]
    rate, bank = rt.policy_rate(banks, code)
    src = banks.set_index("ccy").loc[code, "source"] if code in set(banks["ccy"]) else ""
    y10 = ten.get(code, np.nan)
    body = (f'<div style="font-size:1.05rem;color:{ui.INK};margin-bottom:8px">'
            f'<b>{code}</b> <span class="q-meta">{ui.esc(name)}</span></div>'
            f'<div class="q-meta">Policy rate - {ui.esc(bank)}</div>'
            f'<div class="q-num" style="font-size:1.25rem">'
            f'{"n/a" if rate is None else f"{rate:.2f}%"}</div>'
            f'<div class="q-meta" style="margin-bottom:8px">{ui.esc(src)}</div>'
            f'<div class="q-meta">10Y government yield</div>'
            f'<div class="q-num" style="font-size:1.25rem">'
            f'{"n/a" if pd.isna(y10) else f"{y10:.2f}%"}</div>')
    return ui.box("", body)


def _diff_box(base: str, quote: str, policy: dict, ten: dict) -> str:
    carry = policy.get(base, np.nan) - policy.get(quote, np.nan)
    y10 = ten.get(base, np.nan) - ten.get(quote, np.nan)

    def fmt(v):
        return "n/a" if pd.isna(v) else f"{v:+.2f} pp"

    body = (f'<div class="q-meta">Policy-rate differential ({base} - {quote})</div>'
            f'<div class="q-num {ui.tone(carry)}" style="font-size:1.5rem">{fmt(carry)}</div>'
            f'<div class="q-meta" style="margin:4px 0 12px 0">positive = holding {base} '
            f'against {quote} earns carry</div>'
            f'<div class="q-meta">10Y yield differential</div>'
            f'<div class="q-num {ui.tone(y10)}" style="font-size:1.25rem">{fmt(y10)}</div>')
    return ui.box("Carry", body)


def _pairs_table(table: pd.DataFrame, selected: str) -> str:
    """Custom HTML table: pair badges, rate, coloured changes, vol, carry, sparkline."""
    def chg(v, unit="%", scale=100):
        if pd.isna(v):
            return '<td class="q-flat">-</td>'
        v = v * scale
        return f'<td class="{ui.tone(v)}">{v:+.2f}{unit}</td>'

    head = ("<tr><th>Pair</th><th>Rate</th><th>1D</th><th>1W</th><th>1M</th><th>YTD</th>"
            "<th>1Y</th><th>Vol 3M</th><th>Carry</th><th>10Y diff</th><th>3 months</th></tr>")
    rows = []
    for r in table.to_dict("records"):
        base, quote = r["pair"][:3], r["pair"][3:]
        rate = f"{r['last']:,.4f}" if r["last"] < 20 else f"{r['last']:,.2f}"
        rows.append(
            f'<tr class="{"sel" if r["pair"] == selected else ""}">'
            f'<td><span class="q-ccy">{base}</span><span class="q-slash">/</span>'
            f'<span class="q-ccy q-ccy-2">{quote}</span>'
            f'<div class="q-pair-name">{ui.esc(fx.CURRENCIES[base][0])} priced in '
            f'{ui.esc(fx.CURRENCIES[quote][0])}</div></td>'
            f'<td class="q-rate">{rate}</td>'
            + "".join(chg(r[h]) for h in ["1D", "1W", "1M", "YTD", "1Y"])
            + f'<td class="q-flat">{r["vol_3m"] * 100:.1f}%</td>'
            + chg(r["carry"], " pp", 1) + chg(r["y10_diff"], " pp", 1)
            + f'<td class="q-spark">{ui.sparkline(r["trend"], 110, 28)}</td></tr>')
    return f'<div class="q-table-wrap"><table class="q-table">{head}{"".join(rows)}</table></div>'


def render() -> None:
    pairs = fx.load_pairs()
    banks = rt.central_bank_table(core.load_rates())
    policy = dict(zip(banks["ccy"], banks["rate"]))
    ten = core.ten_year_by_currency()
    all_pairs = tuple(dict.fromkeys([*pairs, *USD_PAIRS.values()]))
    closes = core.load_fx(all_pairs)
    table = fx.pair_table(closes, pairs, policy, ten)

    # pulse
    pulse = [p for p in ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCNY"]
             if p in closes]
    cards = []
    _, perf = core.market()
    cards.append(core.kpi_from_perf(perf, "DX-Y.NYB", "Dollar index"))
    for p in pulse:
        s = closes[p].dropna()
        d1 = s.iloc[-1] / s.iloc[-2] - 1
        m1 = s.iloc[-1] / s.loc[:s.index[-1] - pd.DateOffset(months=1)].iloc[-1] - 1
        cards.append(ui.kpi_card(fx.label(p), f"{s.iloc[-1]:,.4f}", d1, f"{d1 * 100:+.2f}%",
                                 s.iloc[-63:].tolist(), f"1M {m1 * 100:+.2f}%"))
    ui.section("FX pulse", "last close, change on the day, 3-month trend")
    ui.kpi_grid(cards)

    # pairs: picker + table
    head, menu = st.columns([5, 1], vertical_alignment="bottom")
    with head:
        ui.section("My pairs", "pick a pair to open it below")
    with menu.popover("Edit pairs", icon=":material/tune:", use_container_width=True):
        codes = list(fx.CURRENCIES)
        c1, c2 = st.columns(2)
        base = c1.selectbox("Base", codes, index=codes.index("EUR"))
        quote = c2.selectbox("Quote", codes, index=codes.index("CHF"))
        if st.button(f"Add {base}/{quote}", icon=":material/add:", use_container_width=True,
                     disabled=base == quote or f"{base}{quote}" in pairs):
            fx.save_pairs([*pairs, f"{base}{quote}"])
            core.load_fx.clear()
            st.rerun()
        st.divider()
        st.caption("Remove a pair")
        for p in pairs:
            r1, r2 = st.columns([4, 1], vertical_alignment="center")
            r1.write(fx.label(p))
            if r2.button("", icon=":material/close:", key=f"rm-{p}", type="tertiary",
                         disabled=len(pairs) == 1, help=f"Remove {fx.label(p)}"):
                fx.save_pairs([x for x in pairs if x != p])
                st.rerun()

    if table.empty:
        st.info("No data for these pairs.")
        return
    order = list(table["pair"])
    current = st.session_state.get("fx_pair")
    if current not in order:
        current = order[0]
    picked = st.pills("Pair", order, default=current, format_func=fx.label,
                      key="fx_pick", label_visibility="collapsed")
    selected = picked or current
    st.session_state.fx_pair = selected
    st.markdown(_pairs_table(table, selected), unsafe_allow_html=True)
    ui.source("Yahoo Finance (FX); FRED (policy rates, 10Y yields). Vol = annualised 3-month "
              "realised volatility. Carry = base minus quote policy rate.")

    # detail
    base, quote = selected[:3], selected[3:]
    s = closes[selected].dropna()
    st.write("")
    head, pick = st.columns([3, 2], vertical_alignment="bottom")
    with head:
        ui.section(f"{fx.label(selected)}  {s.iloc[-1]:,.4f}",
                   f"{fx.CURRENCIES[base][0]} priced in {fx.CURRENCIES[quote][0]}")
    horizon = pick.segmented_control("Horizon", ["1M", "3M", "1Y", "5Y"], default="1Y",
                                     key="fx_horizon", label_visibility="collapsed")
    months = {"1M": 1, "3M": 3, "1Y": 12, "5Y": 60}[horizon or "1Y"]
    window = s.loc[s.index[-1] - pd.DateOffset(months=months):]

    left, right = st.columns([3, 2], gap="medium")
    with left:
        core.plot(charts.price_chart(window, title=f"{fx.label(selected)} - {horizon or '1Y'}"))
        change = window.iloc[-1] / window.iloc[0] - 1
        st.markdown(
            f'<div class="q-meta">Change {change * 100:+.2f}% · high {window.max():,.4f} '
            f'({window.idxmax():%d %b %y}) · low {window.min():,.4f} '
            f'({window.idxmin():%d %b %y})</div>', unsafe_allow_html=True)
    with right:
        b1, b2 = st.columns(2)
        b1.markdown(_rate_box(base, policy, ten, banks), unsafe_allow_html=True)
        b2.markdown(_rate_box(quote, policy, ten, banks), unsafe_allow_html=True)
        st.write("")
        st.markdown(_diff_box(base, quote, policy, ten), unsafe_allow_html=True)

    n1, n2 = st.columns(2, gap="medium")
    for col, code in [(n1, base), (n2, quote)]:
        with col:
            ui.section(f"{code} news", fx.CURRENCIES[code][0])
            items = core.load_currency_news(code)
            if items:
                core.headline_list(items, key=f"fxnews-{code}", thumbs=False)
            else:
                st.caption("No recent dispatch from trusted publishers.")
    ui.source("Finnhub and Google News search (trusted publishers only)")

    # carry map
    ui.section("Carry vs performance", "every currency against the US dollar")
    period = st.segmented_control("Performance window", ["1M", "3M", "YTD", "1Y"],
                                  default="3M", key="carry_window")
    rows = []
    for code, pair in USD_PAIRS.items():
        if pair not in closes or code not in policy or "USD" not in policy:
            continue
        p = closes[pair].dropna()
        end = p.index[-1]
        start = {"1M": end - pd.DateOffset(months=1), "3M": end - pd.DateOffset(months=3),
                 "YTD": pd.Timestamp(end.year - 1, 12, 31),
                 "1Y": end - pd.DateOffset(years=1)}[period or "3M"]
        r = p.iloc[-1] / p.loc[:start].iloc[-1] - 1
        move = r if pair.startswith(code) else 1 / (1 + r) - 1  # currency vs USD
        rows.append({"ccy": code, "name": fx.CURRENCIES[code][0],
                     "carry": policy[code] - policy["USD"], "move": move})
    core.plot(charts.carry_scatter(pd.DataFrame(rows)))
    ui.source("Yahoo Finance (FX), FRED (policy rates). Top-right: high-yielders that "
              "gained against the dollar")

    # idea 6: carry to risk
    ui.section("Carry to risk", "carry per unit of volatility - which currencies pay best for "
                                "the risk taken")
    ctr = mc.carry_to_risk(closes, USD_PAIRS, policy)
    c1, c2 = st.columns([3, 2], gap="medium")
    with c1:
        ratio = ctr.set_index("ccy")["ratio"]
        fig = charts.hbar_chart(ratio, "Carry vs USD ÷ 3-month volatility", suffix="")
        fig.update_traces(marker_color=[charts.BLUE if v >= 0 else "#e66767" for v in ratio],
                          text=[f"{v:+.2f}" for v in ratio])
        core.plot(fig, key="carry-risk", toolbar=False)
    with c2:
        top = ctr.iloc[::-1].head(3)
        lines = "".join(f"<li><b>{r.ccy}</b>: carry {r.carry:+.2f} pp, vol {r.vol:.1f}% → "
                        f"{r.ratio:+.2f}</li>" for r in top.itertuples())
        st.markdown(
            f'<div class="q-read">Holding a currency against the dollar earns the gap between '
            f'the two policy rates (the <b>carry</b>), but exposes you to its swings (the '
            f'<b>volatility</b>). The ratio is a simple Sharpe ratio of the carry trade: the '
            f'higher, the more carry per unit of risk.</div><ul class="q-read">{lines}</ul>'
            f'<div class="q-note">Negative = the currency yields less than the dollar (shorting '
            f'it against USD earns the carry). Left out: '
            f'{", ".join(mc.MANAGED.values())}, whose exchange rates are steered by their '
            f'central bank, so their low day-to-day volatility hides the real devaluation '
            f'risk. Policy rates: FRED (official for USD and EUR, monthly proxies '
            f'elsewhere).</div>', unsafe_allow_html=True)

    # idea 7: what moved the dollar
    ui.section("What moved the dollar", "contribution of each currency to the dollar index (DXY)")
    head, pick = st.columns([3, 2], vertical_alignment="center")
    with head:
        st.markdown('<div class="q-read">The DXY is a fixed basket: euro 57.6%, yen 13.6%, '
                    'pound 11.9%, Canadian dollar 9.1%, Swedish krona 4.2%, Swiss franc 3.6%. '
                    'Each bar is how much one currency added to or took from the index.</div>',
                    unsafe_allow_html=True)
    window = pick.segmented_control("Period", ["1W", "1M", "3M", "YTD", "1Y"], default="1M",
                                    key="dxy_window", label_visibility="collapsed") or "1M"
    end = closes.index[-1]
    start = {"1W": end - pd.DateOffset(weeks=1), "1M": end - pd.DateOffset(months=1),
             "3M": end - pd.DateOffset(months=3), "YTD": pd.Timestamp(end.year - 1, 12, 31),
             "1Y": end - pd.DateOffset(years=1)}[window]
    parts = mc.dxy_contributions(closes, start)
    core.plot(charts.waterfall_chart(parts, "Dollar index", f"Dollar index move over {window}, "
                                     "split by currency (%)"), key="dxy-waterfall", toolbar=False)
    ui.source("Yahoo Finance (FX); ICE US Dollar Index weights. Log contributions, they add up "
              "to the index move")

    # COT
    ui.section("Positioning: currency futures (COT)", "speculators' bets against the dollar")
    core.cot_block("FX", "fx", note="For currency futures, long = long the currency against "
                   "the US dollar (long yen futures = betting the yen rises).")


render()
