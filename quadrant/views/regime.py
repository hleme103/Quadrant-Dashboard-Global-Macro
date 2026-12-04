"""Macro regime (Mini-project C): where the US economy sits on the growth-inflation map,
why, what each regime has meant for markets, and its history."""

import pandas as pd
import streamlit as st

from quadrant import charts
from quadrant import core
from quadrant import macro as mc
from course import growth_inflation_map as gim
from quadrant import ui

DESCRIPTIONS = {
    "g_up__pi_down": "Growth is picking up while inflation is easing.",
    "g_up__pi_up": "Growth and inflation are both picking up: the economy is heating up.",
    "g_down__pi_down": "Growth and inflation are both slowing: the economy is cooling down.",
    "g_down__pi_up": "Growth is slowing while inflation is picking up.",
}


def _quarter(p) -> str:
    p = pd.Timestamp(p)
    return f"Q{p.quarter} {p:%Y}"


def _weeks(days: float) -> str:
    weeks = days / 7
    return f"{weeks:.0f} weeks" if weeks < 9 else f"{weeks / 4.35:.1f} months"


def _runs(boxes: pd.Series) -> pd.DataFrame:
    labeled = boxes.dropna()
    run_id = labeled.ne(labeled.shift()).cumsum()
    dates = labeled.index.to_series()
    return pd.DataFrame({"box": labeled.groupby(run_id).first(),
                         "start": dates.groupby(run_id.values).first().values,
                         "end": dates.groupby(run_id.values).last().values})


def _hero(d: dict) -> str:
    cell, name, g, pi = ui.REGIMES[d["box"]]
    color = ui.LOGO_COLORS[cell]
    prev = ui.REGIMES[d["previous"]][1] if d["previous"] else "-"
    length = (pd.Timestamp.today().normalize() - pd.Timestamp(d["since"])).days
    return (f'<div class="q-hero" style="--accent:{color}">'
            f'<div class="q-hero-quad">{ui.logo_svg(96, cell)}</div><div>'
            f'<div class="q-hero-kicker">US economy today · growth-inflation map</div>'
            f'<div class="q-hero-name">{name}</div>'
            f'<div class="q-hero-desc">{DESCRIPTIONS[d["box"]]}</div>'
            f'<div class="q-chips">'
            f'<span class="q-chip">Growth <b>{g} {"accelerating" if g == "↑" else "slowing"}</b></span>'
            f'<span class="q-chip">Inflation <b>{pi} {"rising" if pi == "↑" else "easing"}</b></span>'
            f'<span class="q-chip">Since <b>{pd.Timestamp(d["since"]):%d %b %Y}</b> · {_weeks(length)}</span>'
            f'<span class="q-chip">Previously <b>{prev}</b></span>'
            f'</div></div></div>')


def _print_block(kind: str, rel: pd.DataFrame, key: str) -> None:
    rel = rel.sort_values("release_date")
    now, prev = rel.iloc[-1], rel.iloc[-2]
    up = now["value"] > prev["value"]
    color = ui.UP if up else ui.DOWN
    if kind == "gdp":
        kicker = "Growth · US real GDP, first estimate"
        head = (f'<span class="q-num">{now["value"]:.1f}%</span> annualised in '
                f'{_quarter(now["period"])}, vs {prev["value"]:.1f}% in {_quarter(prev["period"])}')
        verdict = "accelerating ↑" if up else "slowing ↓"
        last = rel.iloc[-10:]
        labels = [f"Q{pd.Timestamp(p).quarter} {pd.Timestamp(p):%y}" for p in last["period"]]
        note = "Each bar is a quarter's first estimate of real GDP growth (annualised)."
    else:
        kicker = "Inflation · US consumer prices (CPI), year on year"
        head = (f'<span class="q-num">{now["value"]:.1f}%</span> in '
                f'{pd.Timestamp(now["period"]):%B %Y}, vs {prev["value"]:.1f}% in '
                f'{pd.Timestamp(prev["period"]):%B}')
        verdict = "rising ↑" if up else "easing ↓"
        last = rel.iloc[-12:]
        labels = [f"{pd.Timestamp(p):%b %y}" for p in last["period"]]
        note = "Each bar is one month's CPI inflation over the previous 12 months."
    with st.container(key=f"card-{key}"):
        st.markdown(f'<div class="q-print-kicker">{kicker}</div>'
                    f'<div class="q-print-head">{head} → '
                    f'<b style="color:{color}">{verdict}</b></div>', unsafe_allow_html=True)
        core.plot(charts.prints_chart(labels, last["value"].round(2).tolist()),
                  key=f"prints-{key}", toolbar=False)
        st.markdown(f'<div class="q-note">{note} Blue = higher than the print before, '
                    f'red = lower. Only the direction of the latest move counts.</div>',
                    unsafe_allow_html=True)


def _stat_cards(boxes: pd.Series, current: str) -> str:
    runs = _runs(boxes)
    labeled = boxes.dropna()
    cards = []
    for box in charts.REGIME_ORDER:
        cell, name, g, pi = ui.REGIMES[box]
        r = runs[runs["box"] == box]
        share = (labeled == box).mean()
        avg = ((r["end"] - r["start"]).dt.days + 1).mean()
        last = "now" if box == current else f"{pd.Timestamp(r['end'].max()):%b %Y}"
        cards.append(
            f'<div class="q-stat{" now" if box == current else ""}" style="--c:{ui.LOGO_COLORS[cell]}">'
            f'<div class="q-stat-name">{name}</div>'
            f'<div class="q-stat-arrows">growth {g} · inflation {pi}</div>'
            f'<div class="q-stat-big">{share:.0%}</div>'
            f'<div class="q-note">of trading days since {labeled.index[0]:%Y}</div>'
            f'<div class="q-stat-row"><span>Episodes</span><span>{len(r)}</span></div>'
            f'<div class="q-stat-row"><span>Typical length</span><span>{_weeks(avg)}</span></div>'
            f'<div class="q-stat-row"><span>Last seen</span><span>{last}</span></div></div>')
    return f'<div class="q-stat-grid">{"".join(cards)}</div>'


def _scorecard() -> None:
    """US economy scorecard: latest print, previous one, good or bad for the economy."""
    ui.section("US economy scorecard", "latest official data vs the previous release")
    cards = []
    for r in mc.scorecard(core.load_macro()):
        if r["up"] is None:
            arrow, cls = "→", "q-flat"
        else:
            arrow = "↑" if r["up"] else "↓"
            cls = "q-good" if r["up"] == r["good_if_up"] else "q-bad"
        cards.append(
            f'<div class="q-score"><div class="q-score-name">{r["name"]}</div>'
            f'<div class="q-score-sub">{r["sub"]}</div>'
            f'<div class="q-score-row"><div>'
            f'<div class="q-score-val">{r["value"]} <span class="{cls}">{arrow}</span></div>'
            f'<div class="q-score-prev">prev. {r["prev"]} · {pd.Timestamp(r["date"]):%b %Y}</div>'
            f'</div>{ui.sparkline(r["trend"].tolist(), 90, 30, ui.INK_2)}</div></div>')
    st.markdown(f'<div class="q-stat-grid">{"".join(cards)}</div>', unsafe_allow_html=True)
    st.markdown('<div class="q-note" style="margin-top:6px">Arrow colour: blue = good news '
                'for the economy (e.g. unemployment down, payrolls up), red = bad news. For '
                'inflation, higher is counted as bad news. Values are the latest vintage, '
                'not first prints (unlike Map B).</div>', unsafe_allow_html=True)
    ui.source("FRED - BLS payrolls (PAYEMS), unemployment (UNRATE), DOL jobless claims "
              "(ICSA), BEA core PCE (PCEPILFE), Census retail sales (RSAFS), Fed industrial "
              "production (INDPRO)")


def render() -> None:
    if not core.map_b_ready():
        ui.section("Macro regime", "no data yet")
        if st.button("Download macro data (2-3 min)"):
            with st.spinner("Downloading..."):
                gim.download_all(offline=False)
                core.load_map_b.clear()
                st.rerun()
        return

    d = core.regime_details()
    _, boxes, table, releases = core.load_map_b()

    # 1. Where we are
    st.markdown(_hero(d), unsafe_allow_html=True)

    # 2. Why
    ui.section("Why", "the regime only looks at the direction of the latest official print")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        _print_block("gdp", releases[releases["series"] == "gdp"], "gdp")
    with c2:
        _print_block("cpi", releases[releases["series"] == "cpi"], "cpi")

    # 2b. The rest of the economy (idea 9)
    _scorecard()

    # 3. What it has meant for markets
    name = ui.REGIMES[d["box"]][1]
    best, worst = d["returns"][0], d["returns"][-1]
    ui.section("What each regime has meant for markets",
               f"{d['first']:%b %Y} – {d['last']:%b %Y}")
    st.markdown(
        f'<div class="q-read">Each cell is the <b>average yearly return of an asset above '
        f'cash</b> (3-month T-bills) on the days the economy was in that regime. '
        f'In <b>{name}</b> periods, like today, {best[0].split(" (")[0].lower()} did best '
        f'(<b>{best[1] * 100:+.1f}%</b> a year) and {worst[0].split(" (")[0].lower()} did worst '
        f'(<b>{worst[1] * 100:+.1f}%</b>).</div>', unsafe_allow_html=True)
    with st.container(key="card-heatmap"):
        core.plot(charts.regime_returns_heatmap(table, d["box"]), key="regime-heat", toolbar=False)
    st.markdown('<div class="q-note">Historical averages over many episodes: they describe '
                'the past, not a forecast, and individual episodes can differ a lot. '
                'Not investment advice.</div>', unsafe_allow_html=True)

    # 4. How often, how long
    ui.section("How often and for how long", "share of time, number of spells, typical length")
    st.markdown(_stat_cards(boxes, d["box"]), unsafe_allow_html=True)

    # 5. History
    ui.section("Regime history", "hover a block for its dates · zoom with the buttons")
    with st.container(key="card-ribbon"):
        core.plot(charts.regime_ribbon(boxes), key="regime-ribbon")

    # 6. Method
    with st.expander("Method and sources"):
        st.markdown(
            "- **Growth** = US real GDP growth, quarter on quarter, annualised, as first "
            "published by the BEA (advance estimate). Source: ALFRED, St. Louis Fed.\n"
            "- **Inflation** = US CPI, year on year, not seasonally adjusted (never revised). "
            "Source: BLS via FRED. Each CPI is dated on the 20th of the following month.\n"
            "- **Regime** = for each print, is it higher (↑) or lower (↓) than the previous "
            "one? The latest growth arrow and the latest inflation arrow give one of four "
            "boxes. A new print counts from the next trading day.\n"
            "- **Returns** = daily log return of each asset minus the 3-month T-bill (^IRX), "
            "averaged over the days in each box, x252. Assets from Yahoo Finance: S&P 500 "
            "total return (^SP500TR), US Treasuries (VFITX fund), gold, copper, wheat and "
            "crude futures, dollar index.\n"
            "- Script: `growth_inflation_map.py` (Mini-project C, session 7).")
        if st.button("Refresh macro data (2-3 min)"):
            with st.spinner("Downloading prices (Yahoo Finance) and first prints (ALFRED)..."):
                try:
                    gim.download_all(offline=False)
                    core.load_map_b.clear()
                    st.rerun()
                except Exception as err:
                    st.error(f"Download failed: {err}")


render()
