"""Dashboard: market pulse, world map with country drill-down, top stories."""

import streamlit as st

from quadrant import charts
from quadrant import core
from quadrant import ui
from quadrant import world as wd

PULSE = [  # ticker, label, decimals, asset class (sets the card accent)
    ("^GSPC", "S&P 500", 2, "Equities"), ("^STOXX50E", "Euro Stoxx 50", 2, "Equities"),
    ("^N225", "Nikkei 225", 0, "Equities"), ("^VIX", "VIX", 2, "Equities"),
    ("FRED:DGS10", "US 10Y", 2, "Rates"), ("FRED:2s10s", "US 2s10s", 0, "Rates"),
    ("DX-Y.NYB", "Dollar index", 2, "FX"), ("EURUSD=X", "EUR/USD", 4, "FX"),
    ("GC=F", "Gold", 1, "Commodities"), ("CL=F", "WTI crude", 2, "Commodities"),
    ("HG=F", "Copper", 3, "Commodities"), ("BTC-USD", "Bitcoin", 0, "Crypto"),
]
MAP_LAYERS = {  # layer -> (column prefix, legend label)
    "Equity": ("eq", "Equity index"),
    "FX": ("fx", "Currency vs USD"),
    "10Y yield": ("y10", "10Y yield"),
}
HORIZONS = ["1D", "1M", "YTD"]


def _map_card() -> None:
    world_table, world_closes = core.load_world()
    names = dict(zip(world_table["iso3"], world_table["country"]))
    st.session_state.setdefault("map_country", "USA")

    with st.container(key="card-map"):
        head, pick = st.columns([3, 2], vertical_alignment="center")
        with head:
            ui.section("World", "scroll to zoom · drag to move · click a dot")
        layer = pick.segmented_control("Layer", list(MAP_LAYERS), default="Equity",
                                       key="map_layer", label_visibility="collapsed") or "Equity"
        prefix, legend = MAP_LAYERS[layer]
        chart_slot = st.empty()
        if prefix == "y10":
            column, label = "y10_level", "10Y yield (level)"
        else:  # period picker under the map, on the right
            _, right = st.columns([3, 2])
            horizon = right.segmented_control("Period", HORIZONS, default="1M",
                                              key=f"map_horizon_{prefix}",
                                              label_visibility="collapsed") or "1M"
            column, label = f"{prefix}_{horizon}", f"{legend} {horizon}"
        with chart_slot:
            event = st.plotly_chart(
                charts.world_map(world_table, column, label, prefix == "y10",
                                 st.session_state.map_country),
                use_container_width=True,
                config={"scrollZoom": True, "displayModeBar": True, "displaylogo": False,
                        "modeBarButtons": [["zoomInGeo", "zoomOutGeo", "resetGeo"]]},
                on_select="rerun", selection_mode="points", key="world_map")
    points = (event or {}).get("selection", {}).get("points", []) if event else []
    iso_by_name = {v: k for k, v in names.items()}
    clicked = next((iso_by_name[p["customdata"][0]] for p in points
                    if p.get("customdata") and p["customdata"][0] in iso_by_name), None)
    if clicked and clicked != st.session_state.get("map_last_click"):
        st.session_state.map_last_click = clicked
        if clicked != st.session_state.map_country:
            st.session_state.map_country = clicked
            st.rerun()

    iso = st.session_state.map_country
    with st.container(key="card-country"):
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        with c1:
            ui.section(names[iso], f"{wd.COUNTRIES[iso][2]} · currency · 10Y yield")
        choice = c2.selectbox("Country", list(names), format_func=names.get,
                              index=list(names).index(iso), label_visibility="collapsed")
        if choice != iso:
            st.session_state.map_country = choice
            st.rerun()
        core.country_panel(iso, world_table, world_closes)
        feed = core.load_country_feed(iso, True)[:4]
        st.markdown(f'<div class="q-box-title" style="margin-top:14px">Latest on '
                    f'{ui.esc(names[iso])}</div>', unsafe_allow_html=True)
        if feed:
            core.headline_list(feed, key=f"country-{iso}", thumbs=False)
        else:
            st.caption("No recent dispatch from trusted publishers.")
    ui.source("Yahoo Finance (indices, FX), FRED (10Y: US daily, others OECD monthly), "
              "Finnhub and Google News (trusted publishers)")


def render() -> None:
    _, perf = core.market()
    ui.section("Market pulse", "last close · change on the day · 3-month trend")
    ui.kpi_grid([core.kpi_from_perf(perf, t, label, d, cls) for t, label, d, cls in PULSE])
    st.write("")

    left, right = st.columns([3, 2], gap="medium")
    with left:
        _map_card()
    with right:
        with st.container(key="card-news"):
            ui.section("Top stories", "ranked by importance · last 24 h first")
            core.headline_list(core.load_news(100, True)[:7], key="top")
            st.page_link("quadrant/views/news_page.py", label="All news",
                         icon=":material/arrow_forward:")
        ui.source("Finnhub (Reuters, CNBC, Bloomberg...)")


render()
