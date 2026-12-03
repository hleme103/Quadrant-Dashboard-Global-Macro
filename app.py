"""Quadrant - Global Macro Desk.

Entry point of the Streamlit app: brand header, live ticker strip, alerts and the
top navigation. Each page lives in quadrant/views/:
    Dashboard, Rates, FX, Markets, and under "More": Macro regime (Mini-project C),
    Equity-Treasury (Mini-projects A and B), News, TradingView, Sources.

Run with:  uv run streamlit run app.py
"""

from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components

from quadrant import core
from quadrant import markets as mk
from quadrant import tradingview as tv
from quadrant import ui

st.set_page_config(page_title="Quadrant - Global Macro Desk", page_icon=":material/grid_view:",
                   layout="wide")
ui.inject_css()


# --------------------------------------------------------------------------
# Brand header
# --------------------------------------------------------------------------
regime = core.current_regime()
since = ""
if regime:
    labeled = core.load_map_b()[1].dropna()
    since = f"{labeled[labeled.ne(labeled.shift())].index[-1]:%d %b %Y}"
st.markdown(f"""
<div class="q-brand">
  {ui.logo_svg(38)}
  <div><div class="q-brand-name">QUADRANT</div>
       <div class="q-brand-sub">Global Macro Desk · rates · FX · cross-asset · regime</div></div>
  <div class="q-brand-right">{ui.regime_card(regime, since, f"{datetime.now():%d %b %Y · %H:%M}",
                                             core.regime_details())}</div>
</div>""", unsafe_allow_html=True)
html, height = tv.ticker_tape()
components.html(html, height=height)

# --------------------------------------------------------------------------
# Alerts: banner on top, rules managed in the sidebar
# --------------------------------------------------------------------------
_, market_perf = core.market()
rules = mk.load_alerts()
triggered = mk.check_alerts(rules, market_perf)
if core.map_b_ready():
    msg = mk.regime_change(core.load_map_b()[1])
    if msg:
        triggered.append(msg)
for msg in triggered:
    st.warning(msg, icon=":material/notifications_active:")

with st.sidebar:
    st.markdown(f'<div class="q-brand">{ui.logo_svg(22)}<div class="q-brand-name" '
                f'style="font-size:1rem">ALERTS</div></div>', unsafe_allow_html=True)
    st.caption("Checked on every page load. A Map B regime change in the last 7 days is "
               "always flagged.")
    choices = {f"{mk.name_of(t)} ({t})": t
               for t in dict.fromkeys([*mk.UNIVERSE, *mk.load_watchlist()])}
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
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        sign = {"above": ">=", "below": "<=", "move": "|1D| >="}[rule["kind"]]
        c1.write(f"{mk.name_of(rule['ticker'])} {sign} {rule['value']:g}")
        if c2.button("", icon=":material/close:", key=f"del-alert-{i}", help="Delete"):
            rules.pop(i)
            mk.save_alerts(rules)
            st.rerun()
    if not rules:
        st.caption("No alert yet.")

# --------------------------------------------------------------------------
# Navigation
# --------------------------------------------------------------------------
pages = {
    "": [
        st.Page("quadrant/views/dashboard.py", title="Dashboard", icon=":material/space_dashboard:",
                default=True),
        st.Page("quadrant/views/rates_page.py", title="Rates", icon=":material/percent:"),
        st.Page("quadrant/views/fx_page.py", title="FX", icon=":material/currency_exchange:"),
        st.Page("quadrant/views/markets_page.py", title="Markets", icon=":material/candlestick_chart:"),
    ],
    "More": [
        st.Page("quadrant/views/regime.py", title="Macro regime", icon=":material/grid_view:"),
        st.Page("quadrant/views/equity_treasury.py", title="Equity-Treasury", icon=":material/show_chart:"),
        st.Page("quadrant/views/news_page.py", title="News", icon=":material/newspaper:"),
        st.Page("quadrant/views/tradingview_page.py", title="TradingView", icon=":material/monitoring:"),
        st.Page("quadrant/views/sources.py", title="Sources", icon=":material/fact_check:"),
    ],
}
st.navigation(pages, position="top").run()
