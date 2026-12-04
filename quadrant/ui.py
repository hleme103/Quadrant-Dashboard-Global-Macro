"""Quadrant design system: global CSS, logo and small HTML components.

Dark "terminal" look: near-black page, graphite cards with hairline borders,
Inter for text and JetBrains Mono for figures, one accent blue, red for
negative moves. Every component returns HTML for st.markdown(unsafe_allow_html).
"""

from __future__ import annotations

import html
import math

import streamlit as st

# Palette (same steps as charts.py)
PAGE, SURFACE, SURFACE_2 = "#0d0d0d", "#1a1a19", "#222220"
INK, INK_2, MUTED = "#f0efec", "#c3c2b7", "#898781"
BORDER = "rgba(255,255,255,0.08)"
BLUE, RED, ORANGE, AQUA, YELLOW = "#3987e5", "#e66767", "#d95926", "#199e70", "#c98500"
UP, DOWN, FLAT = BLUE, RED, INK_2

# The four Map B boxes, laid out as the quadrant logo:
# top-left g_up__pi_down, top-right g_up__pi_up, bottom-left g_down__pi_down, bottom-right g_down__pi_up
LOGO_COLORS = (BLUE, ORANGE, AQUA, YELLOW)
REGIMES = {  # box -> (logo cell, name, growth arrow, inflation arrow)
    "g_up__pi_down": (0, "Goldilocks", "↑", "↓"),
    "g_up__pi_up": (1, "Reflation", "↑", "↑"),
    "g_down__pi_down": (2, "Disinflation", "↓", "↓"),
    "g_down__pi_up": (3, "Stagflation", "↓", "↑"),
}
# Asset-class accents for KPI cards
CLASS_COLORS = {"Equities": BLUE, "Rates": AQUA, "FX": YELLOW, "Commodities": ORANGE,
                "Crypto": "#9085e9"}


def logo_svg(size: int = 34, active: int | None = None) -> str:
    """Four rounded squares; `active` (0-3) is drawn at full opacity, the others dimmed."""
    gap = max(2, round(size / 12))
    half = (size - gap) / 2
    radius = max(2, round(size / 10))
    cells = []
    for i, color in enumerate(LOGO_COLORS):
        x = 0 if i % 2 == 0 else half + gap
        y = 0 if i < 2 else half + gap
        on = active is None or active == i
        stroke = "" if on else f' stroke="{color}" stroke-opacity="0.35"'
        cells.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{half:.1f}" height="{half:.1f}" '
                     f'rx="{radius}" fill="{color}" fill-opacity="{1 if on else 0.16}"{stroke}/>')
    return (f'<svg width="{size}" height="{size}" viewBox="-1 -1 {size + 2} {size + 2}" '
            f'xmlns="http://www.w3.org/2000/svg">{"".join(cells)}</svg>')


def _quadrant_legend(active: str) -> str:
    """2x2 grid naming the four regimes, the active one lit."""
    order = ["g_up__pi_down", "g_up__pi_up", "g_down__pi_down", "g_down__pi_up"]
    cells = []
    for box in order:
        cell, name, g, pi = REGIMES[box]
        color = LOGO_COLORS[cell]
        on = box == active
        cells.append(
            f'<div class="q-quad-cell{" on" if on else ""}" style="--c:{color}">'
            f'<b>{esc(name)}</b><span>Growth {g} · Inflation {pi}</span></div>')
    return (f'<div class="q-quad-axes"><span class="q-quad-y">Growth ↑ top · ↓ bottom</span>'
            f'<div class="q-quad-grid">{"".join(cells)}</div>'
            f'<span class="q-quad-x">Inflation ↓ left · ↑ right</span></div>')


def regime_popover(d: dict) -> str:
    """Hover panel: the two prints behind the regime, its start, history and sources."""
    import pandas as pd  # local: ui stays light for pages that never show the badge

    cell, name, g_arrow, pi_arrow = REGIMES[d["box"]]
    g_now, g_prev = d["gdp"]
    c_now, c_prev = d["cpi"]

    def q(p):
        p = pd.Timestamp(p)
        return f"{p:%Y}Q{p.quarter}"

    prev_name = REGIMES[d["previous"]][1] if d.get("previous") else "-"
    rows = "".join(
        f'<tr><td>{esc(n)}</td><td class="{tone(v)}">{v * 100:+.1f}%</td></tr>'
        for n, v in d["returns"])
    return f"""
<div class="q-regime-pop">
  <div class="q-pop-title">How to read it</div>
  <div class="q-pop-text">Map B (course, session 7) does not ask whether growth or inflation are
    high, but whether the <b>latest first print moved up or down versus the previous one</b>.
    Rows are growth, columns are inflation; the lit square is today's regime.</div>
  {_quadrant_legend(d["box"])}

  <div class="q-pop-title">Why {esc(name)} today</div>
  <table class="q-pop-table">
    <tr><td>Growth {g_arrow}</td><td>US real GDP, advance estimate {q(g_now["period"])}:
      <b>{g_now["value"]:.1f}%</b> annualised vs <b>{g_prev["value"]:.1f}%</b> in {q(g_prev["period"])}
      <span>first visible {pd.Timestamp(g_now["release_date"]):%d %b %Y}</span></td></tr>
    <tr><td>Inflation {pi_arrow}</td><td>US CPI, {pd.Timestamp(c_now["period"]):%b %Y}:
      <b>{c_now["value"]:.1f}%</b> y/y vs <b>{c_prev["value"]:.1f}%</b> in {pd.Timestamp(c_prev["period"]):%b %Y}
      <span>dated {pd.Timestamp(c_now["release_date"]):%d %b %Y}</span></td></tr>
    <tr><td>Since</td><td><b>{pd.Timestamp(d["since"]):%d %b %Y}</b>, the first trading day
      after the print that changed the regime. Previous regime: <b>{esc(prev_name)}</b>.</td></tr>
  </table>

  <div class="q-pop-title">In past {esc(name)} periods</div>
  <div class="q-pop-text">{d["days"]:,} trading days ({d["share"]:.0%} of the sample,
    {pd.Timestamp(d["first"]):%Y}-{pd.Timestamp(d["last"]):%Y}). Average annualised return
    above cash on those days:</div>
  <table class="q-pop-table q-pop-returns">{rows}</table>
  <div class="q-pop-note">Historical averages, not a forecast and not investment advice.</div>

  <div class="q-pop-title">Sources</div>
  <div class="q-pop-text">GDP: BEA advance estimate (first print), from ALFRED, St. Louis Fed.
    CPI: BLS, not seasonally adjusted (never revised), from FRED; dated on the 20th of the
    following month. Returns: Yahoo Finance (S&amp;P 500 TR, VFITX, futures, DXY) minus the
    3-month T-bill (^IRX). Full table: More &rsaquo; Macro regime.</div>
</div>"""


def regime_card(box: str | None, since: str = "", updated: str = "",
                details: dict | None = None) -> str:
    """Header badge: the quadrant with the active regime lit, its name and the two arrows.
    Hovering it opens the explanation panel."""
    if not box:
        return f'<div class="q-regime-card"><div class="q-regime-meta">Updated {esc(updated)}</div></div>'
    cell, name, g, pi = REGIMES[box]
    color = LOGO_COLORS[cell]
    # one line: blank lines or indents inside st.markdown HTML would turn into code blocks
    pop = " ".join(line.strip() for line in regime_popover(details).splitlines()) if details else ""
    return (f'<div class="q-regime-wrap" style="--accent:{color}">'
            f'<div class="q-regime-card">'
            f'<div class="q-regime-quad">{logo_svg(40, cell)}</div>'
            f'<div><div class="q-regime-kicker">Macro regime · Map B '
            f'<span class="q-regime-info">ⓘ hover for details</span></div>'
            f'<div class="q-regime-name">{esc(name)}</div>'
            f'<div class="q-regime-meta">Growth <b>{g}</b> &nbsp; Inflation <b>{pi}</b>'
            f'{f" &nbsp;·&nbsp; since {esc(since)}" if since else ""}</div></div>'
            f'<div class="q-regime-time">Updated<br><b>{esc(updated)}</b></div></div>'
            f'{pop}</div>')


CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

html, body, .stApp, .stMarkdown, .stMarkdown p, [data-testid="stWidgetLabel"] p,
[data-testid="stCaptionContainer"], h1, h2, h3, h4 {{
  font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
}}
.stApp {{ background: {PAGE}; }}
.block-container {{ padding-top: 4.8rem; padding-bottom: 3rem; max-width: 1480px; }}
iframe[title="st.iframe"], .stIFrame {{ border-radius: 12px; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
h2 {{ font-size: 1.15rem !important; font-weight: 600 !important; }}
[data-testid="stHeader"] {{ background: rgba(13,13,13,0.92); backdrop-filter: blur(8px);
  border-bottom: 1px solid {BORDER}; }}
[data-testid="stSidebar"] {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
[data-testid="stMetric"] {{ background: {SURFACE}; border: 1px solid {BORDER};
  border-radius: 12px; padding: 12px 16px; }}
[data-testid="stMetricValue"] {{ font-family: 'JetBrains Mono', monospace; font-size: 1.45rem; }}
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > .q-card-marker) {{
  background: {SURFACE}; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; }}
.stTabs [data-baseweb="tab"] {{ height: 38px; padding: 0 14px; border-radius: 8px 8px 0 0; }}
.js-plotly-plot, .stPlotlyChart {{ border-radius: 12px; overflow: hidden; }}
[data-testid="stDataFrame"] {{ border: 1px solid {BORDER}; border-radius: 12px; overflow: hidden; }}
a {{ color: {BLUE}; }}

/* brand bar */
.q-brand {{ display:flex; align-items:center; gap:14px; margin: 0 0 6px 0; }}
.q-brand-name {{ font-size: 1.55rem; font-weight: 700; color: {INK}; letter-spacing: 0.08em; }}
.q-brand-sub {{ color: {MUTED}; font-size: 0.82rem; letter-spacing: 0.02em; }}
.q-brand-right {{ margin-left:auto; }}
.q-regime-card {{ display:flex; align-items:center; gap:14px; padding:10px 16px 10px 12px;
  background: linear-gradient(135deg, color-mix(in srgb, var(--accent, {BLUE}) 14%, {SURFACE}) 0%, {SURFACE} 60%);
  border:1px solid {BORDER}; border-radius:14px; white-space:nowrap; }}
.q-regime-quad {{ filter: drop-shadow(0 0 10px color-mix(in srgb, var(--accent, {BLUE}) 45%, transparent)); }}
.q-regime-kicker {{ color:{MUTED}; font-size:0.66rem; text-transform:uppercase; letter-spacing:.09em; }}
.q-regime-name {{ color:{INK}; font-size:1.12rem; font-weight:700; letter-spacing:.01em; line-height:1.25; }}
.q-regime-meta {{ color:{INK_2}; font-size:0.76rem; }}
.q-regime-meta b {{ color:var(--accent, {INK}); font-size:0.9rem; }}
.q-regime-time {{ margin-left:8px; padding-left:14px; border-left:1px solid {BORDER}; color:{MUTED};
  font-size:0.68rem; line-height:1.5; text-transform:uppercase; letter-spacing:.06em; }}
.q-regime-time b {{ color:{INK_2}; font-weight:500; text-transform:none; letter-spacing:0;
  font-family:'JetBrains Mono', monospace; font-size:0.74rem; }}

/* regime hover panel */
.q-regime-wrap {{ position:relative; }}
.q-regime-wrap::after {{ content:""; position:absolute; left:0; right:0; top:100%; height:12px; }}
.q-regime-wrap .q-regime-card {{ cursor:help; transition:border-color .15s; }}
.q-regime-wrap:hover .q-regime-card {{ border-color: color-mix(in srgb, var(--accent) 55%, transparent); }}
.q-regime-info {{ text-transform:none; letter-spacing:0; color:{MUTED}; opacity:.75; margin-left:6px; }}
.q-regime-pop {{ display:none; position:absolute; right:0; top:calc(100% + 8px); z-index:9999;
  width:520px; max-height:72vh; overflow:auto; white-space:normal; text-align:left;
  background:{SURFACE_2}; border:1px solid rgba(255,255,255,0.14); border-radius:14px;
  padding:16px 18px; box-shadow:0 18px 48px rgba(0,0,0,0.55); }}
.q-regime-wrap:hover .q-regime-pop {{ display:block; }}
.q-pop-title {{ color:{INK}; font-weight:600; font-size:0.86rem; margin:12px 0 6px 0; }}
.q-pop-title:first-child {{ margin-top:0; }}
.q-pop-text {{ color:{INK_2}; font-size:0.8rem; line-height:1.5; }}
.q-pop-text b {{ color:{INK}; }}
.q-pop-note {{ color:{MUTED}; font-size:0.72rem; margin-top:4px; }}
.q-pop-table {{ width:100%; border-collapse:collapse; font-size:0.79rem; color:{INK_2}; }}
.q-pop-table td {{ padding:5px 6px; border-top:1px solid {BORDER}; vertical-align:top; }}
.q-pop-table td:first-child {{ color:{MUTED}; white-space:nowrap; width:1%; }}
.q-pop-table b {{ color:{INK}; font-family:'JetBrains Mono', monospace; }}
.q-pop-table span {{ display:block; color:{MUTED}; font-size:0.72rem; }}
.q-pop-returns td:last-child {{ text-align:right; font-family:'JetBrains Mono', monospace; }}
.q-quad-axes {{ margin-top:10px; }}
.q-quad-y, .q-quad-x {{ display:block; color:{MUTED}; font-size:0.68rem; margin:2px 0; }}
.q-quad-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:6px; }}
.q-quad-cell {{ border-radius:10px; padding:8px 10px; border:1px solid {BORDER};
  background: color-mix(in srgb, var(--c) 8%, transparent); }}
.q-quad-cell b {{ display:block; color:{INK_2}; font-size:0.82rem; }}
.q-quad-cell span {{ color:{MUTED}; font-size:0.7rem; }}
.q-quad-cell.on {{ background: color-mix(in srgb, var(--c) 30%, transparent);
  border-color: var(--c); box-shadow: 0 0 14px color-mix(in srgb, var(--c) 35%, transparent); }}
.q-quad-cell.on b {{ color:{INK}; }}

/* bordered containers become cards */
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:14px !important; }}
[class*="st-key-card-"] {{
  background:{SURFACE}; border:1px solid {BORDER}; border-radius:14px; padding:14px 16px 10px 16px; }}

/* map period picker sits bottom-right */
[class*="st-key-map_horizon"] {{ display:flex; justify-content:flex-end; margin-top:-6px; }}

/* custom tables (FX pairs) */
.q-table-wrap {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:14px;
  overflow-x:auto; margin-top:4px; }}
.q-table {{ width:100%; border-collapse:collapse; font-size:0.84rem; border:none !important; margin:0; }}
.q-table th, .q-table td {{ border-left:none !important; border-right:none !important;
  border-top:none !important; background:transparent; }}
.q-table th {{ color:{MUTED}; font-weight:500; font-size:0.68rem; text-transform:uppercase;
  letter-spacing:.07em; text-align:right; padding:12px 14px 10px 14px;
  border-bottom:1px solid {BORDER}; white-space:nowrap; }}
.q-table th:first-child, .q-table td:first-child {{ text-align:left; }}
.q-table td {{ padding:10px 14px; text-align:right; border-bottom:1px solid rgba(255,255,255,0.04);
  font-family:'JetBrains Mono', monospace; white-space:nowrap; }}
.q-table tr:last-child td {{ border-bottom:none; }}
.q-table tr:hover td {{ background: rgba(255,255,255,0.025); }}
.q-table tr.sel td {{ background: color-mix(in srgb, {BLUE} 10%, transparent); }}
.q-table tr.sel td:first-child {{ box-shadow: inset 3px 0 0 {BLUE}; }}
.q-table .q-rate {{ color:{INK}; font-weight:500; }}
.q-table .q-spark {{ padding:4px 14px; }}
.q-ccy {{ display:inline-block; font-family:'JetBrains Mono', monospace; font-weight:600;
  font-size:0.8rem; color:{INK}; background:rgba(57,135,229,0.16); border:1px solid rgba(57,135,229,0.35);
  border-radius:6px; padding:1px 6px; }}
.q-ccy-2 {{ background:rgba(255,255,255,0.05); border-color:rgba(255,255,255,0.12); }}
.q-slash {{ color:{MUTED}; margin:0 4px; }}
.q-pair-name {{ font-family:'Inter', sans-serif; color:{MUTED}; font-size:0.7rem; margin-top:3px; }}
[class*="st-key-fx_pick"] [data-testid="stPills"] button, .st-key-fx_pick button {{
  font-family:'JetBrains Mono', monospace; }}

/* COT range gauge */
.q-cot-name {{ font-family:'Inter', sans-serif; color:{INK}; font-weight:600; }}
.q-range-cell {{ min-width:170px; }}
.q-range {{ position:relative; height:6px; border-radius:3px; margin:6px 0 4px 0;
  background: linear-gradient(90deg, #e66767 0%, #3a3a37 50%, {BLUE} 100%); opacity:.85; }}
.q-range-dot {{ position:absolute; top:-4px; width:14px; height:14px; margin-left:-7px;
  border-radius:50%; background:{INK}; border:2px solid {SURFACE}; }}
.q-range-lbl {{ display:flex; justify-content:space-between; font-size:0.64rem; color:{MUTED}; }}
.q-range-lbl b {{ color:{INK}; font-size:0.72rem; }}
/* scorecard + curve regime cards */
.q-score {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px; padding:12px 14px; }}
.q-score-name {{ color:{INK}; font-weight:600; font-size:0.88rem; }}
.q-score-sub {{ color:{MUTED}; font-size:0.7rem; margin-bottom:6px; }}
.q-score-val {{ font-family:'JetBrains Mono', monospace; color:{INK}; font-size:1.3rem; }}
.q-score-prev {{ color:{MUTED}; font-size:0.74rem; font-family:'JetBrains Mono', monospace; }}
.q-score-row {{ display:flex; justify-content:space-between; align-items:flex-end; gap:8px; }}
.q-good {{ color:{BLUE}; }} .q-bad {{ color:{DOWN}; }}

/* macro regime page */
.q-hero {{ display:flex; gap:22px; align-items:center; padding:22px 24px; border-radius:16px;
  border:1px solid {BORDER};
  background: linear-gradient(120deg, color-mix(in srgb, var(--accent) 18%, {SURFACE}) 0%, {SURFACE} 65%); }}
.q-hero-quad {{ filter: drop-shadow(0 0 18px color-mix(in srgb, var(--accent) 45%, transparent)); flex:none; }}
.q-hero-kicker {{ color:{MUTED}; font-size:0.7rem; text-transform:uppercase; letter-spacing:.1em; }}
.q-hero-name {{ color:{INK}; font-size:2.1rem; font-weight:700; line-height:1.15; margin:2px 0 6px 0; }}
.q-hero-desc {{ color:{INK_2}; font-size:0.95rem; line-height:1.45; max-width:560px; }}
.q-chips {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; }}
.q-chip {{ border:1px solid {BORDER}; border-radius:999px; padding:4px 12px; font-size:0.8rem;
  color:{INK_2}; background: rgba(255,255,255,0.03); }}
.q-chip b {{ color:var(--accent); }}
.q-print-head {{ color:{INK}; font-size:0.95rem; line-height:1.45; }}
.q-print-head .q-num {{ font-size:1.25rem; }}
.q-print-kicker {{ color:{MUTED}; font-size:0.7rem; text-transform:uppercase; letter-spacing:.08em;
  margin-bottom:4px; }}
.q-note {{ color:{MUTED}; font-size:0.76rem; line-height:1.45; }}
.q-read {{ color:{INK_2}; font-size:0.86rem; line-height:1.5; margin:2px 0 10px 0; }}
.q-read b {{ color:{INK}; }}
.q-stat-grid {{ display:grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap:10px; }}
.q-stat {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px; padding:14px 16px;
  border-top:3px solid var(--c); }}
.q-stat.now {{ box-shadow: 0 0 0 1px var(--c) inset; }}
.q-stat-name {{ color:{INK}; font-weight:600; font-size:0.95rem; }}
.q-stat-arrows {{ color:{MUTED}; font-size:0.74rem; margin-bottom:10px; }}
.q-stat-big {{ font-family:'JetBrains Mono', monospace; color:{INK}; font-size:1.5rem; }}
.q-stat-row {{ display:flex; justify-content:space-between; color:{INK_2}; font-size:0.8rem;
  border-top:1px solid {BORDER}; padding-top:6px; margin-top:6px; }}
.q-stat-row span:last-child {{ font-family:'JetBrains Mono', monospace; color:{INK}; }}
.st-key-card-map .js-plotly-plot, .st-key-card-map .stPlotlyChart {{ border-radius:10px; }}
/* tertiary icon buttons in lists */
button[kind="tertiary"] {{ color:{MUTED} !important; padding:0 4px !important; min-height:28px !important; }}
button[kind="tertiary"]:hover {{ color:{INK} !important; }}

/* section header */
.q-section {{ display:flex; align-items:baseline; gap:10px; margin: 18px 0 8px 0; }}
.q-section-title {{ color:{INK}; font-weight:600; font-size:1.02rem; }}
.q-section-sub {{ color:{MUTED}; font-size:0.8rem; }}
.q-source {{ color:{MUTED}; font-size:0.74rem; margin-top:-6px; margin-bottom:8px; }}

/* KPI cards */
.q-kpis {{ display:grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap:10px; }}
.q-kpi {{ position:relative; background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px;
  padding:12px 14px 8px 14px; overflow:hidden; transition: border-color .15s, transform .15s; }}
.q-kpi:hover {{ border-color: rgba(255,255,255,0.18); transform: translateY(-1px); }}
.q-kpi[data-accent]::before {{ content:""; position:absolute; left:0; top:0; bottom:0; width:3px;
  background: var(--accent); opacity:.85; }}
.q-kpi-label {{ color:{MUTED}; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.06em;
  display:flex; justify-content:space-between; gap:6px; }}
.q-kpi-tag {{ color: var(--accent); font-size:0.62rem; letter-spacing:.08em; opacity:.9; }}
.q-kpi-value {{ color:{INK}; font-family:'JetBrains Mono', monospace; font-size:1.28rem; font-weight:500;
  margin-top:2px; white-space:nowrap; }}
.q-kpi-row {{ display:flex; align-items:flex-end; justify-content:space-between; gap:8px;
  flex-wrap:wrap; }}
.q-kpi-row svg {{ flex:none; }}
.q-kpi-chg {{ font-family:'JetBrains Mono', monospace; font-size:0.8rem; white-space:nowrap; }}
.q-kpi-sub {{ color:{MUTED}; font-size:0.72rem; font-family:'JetBrains Mono', monospace;
  white-space:nowrap; }}

/* mini table / rate pills */
.q-pill {{ display:inline-block; font-size:0.68rem; font-weight:700; letter-spacing:.05em;
  padding:2px 8px; border-radius:999px; color:#fff; }}
.q-meta {{ color:{MUTED}; font-size:0.74rem; }}
.q-box {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px; padding:14px 16px; }}
.q-box-title {{ color:{MUTED}; font-size:0.72rem; text-transform:uppercase; letter-spacing:.06em;
  margin-bottom:6px; }}
.q-num {{ font-family:'JetBrains Mono', monospace; color:{INK}; }}
.q-up {{ color:{UP}; }} .q-down {{ color:{DOWN}; }} .q-flat {{ color:{FLAT}; }}

/* news */
.news-card {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px; overflow:hidden; }}
.news-card img {{ width:100%; height:140px; object-fit:cover; display:block; }}
.news-body {{ padding:10px 14px 6px 14px; }}
.news-pill {{ display:inline-block; font-size:0.66rem; font-weight:700; letter-spacing:.05em;
  padding:2px 8px; border-radius:999px; color:#fff; margin-bottom:6px; }}
.news-title {{ color:{INK}; font-weight:600; font-size:0.92rem; line-height:1.32; min-height:3.6em; }}
.news-meta {{ color:{MUTED}; font-size:0.72rem; margin-top:6px; }}
.q-headline {{ display:flex; gap:12px; align-items:flex-start; padding:10px 0;
  border-bottom:1px solid {BORDER}; }}
.q-headline:last-child {{ border-bottom:none; }}
.q-headline img {{ width:92px; height:60px; object-fit:cover; border-radius:8px; flex:none; }}
.q-headline-title {{ color:{INK}; font-weight:600; font-size:0.9rem; line-height:1.3; }}
.q-headline-title a {{ color:{INK}; text-decoration:none; }}
.q-headline-title a:hover {{ color:{BLUE}; }}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(text) -> str:
    return html.escape(str(text))


def tone(value: float | None) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)) or value == 0:
        return "q-flat"
    return "q-up" if value > 0 else "q-down"


def sparkline(values: list[float], width: int = 96, height: int = 30,
              color: str | None = None) -> str:
    """Inline SVG polyline with a soft fill; coloured by the sign of the overall move."""
    vals = [v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    step = width / (len(vals) - 1)
    pts = [(i * step, height - 2 - (v - lo) / span * (height - 4)) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    color = color or (UP if vals[-1] >= vals[0] else DOWN)
    area = f"0,{height} {line} {width},{height}"
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<polygon points="{area}" fill="{color}" fill-opacity="0.12"/>'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.6" '
            f'stroke-linejoin="round" stroke-linecap="round"/></svg>')


def kpi_card(label: str, value: str, change: float | None, change_text: str,
             trend: list[float], sub: str = "", asset_class: str | None = None) -> str:
    accent = CLASS_COLORS.get(asset_class or "")
    attrs = f' data-accent style="--accent:{accent}"' if accent else ""
    tag = f'<span class="q-kpi-tag">{esc(asset_class.upper())}</span>' if accent else ""
    return (f'<div class="q-kpi"{attrs}><div class="q-kpi-label"><span>{esc(label)}</span>{tag}</div>'
            f'<div class="q-kpi-row"><div><div class="q-kpi-value">{esc(value)}</div>'
            f'<div class="q-kpi-chg {tone(change)}">{esc(change_text)}</div>'
            f'<div class="q-kpi-sub">{esc(sub)}</div></div>'
            f'{sparkline(trend)}</div></div>')


def kpi_grid(cards: list[str]) -> None:
    st.markdown(f'<div class="q-kpis">{"".join(cards)}</div>', unsafe_allow_html=True)


def section(title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="q-section"><span class="q-section-title">{esc(title)}</span>'
                f'<span class="q-section-sub">{esc(subtitle)}</span></div>',
                unsafe_allow_html=True)


def source(text: str) -> None:
    st.markdown(f'<div class="q-source">Source: {esc(text)}</div>', unsafe_allow_html=True)


def box(title: str, body_html: str) -> str:
    head = f'<div class="q-box-title">{esc(title)}</div>' if title else ""
    return f'<div class="q-box">{head}{body_html}</div>'


def fmt_change(value: float | None, unit: str) -> str:
    """'+1.23%' for prices (value as a fraction), '+12 bp' for yields (value in bp)."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{value:+.0f} bp" if unit == "bp" else f"{value * 100:+.2f}%"
