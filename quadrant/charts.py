"""Dark, interactive Plotly charts for the desk monitor.

One theme for every chart: dark surface, hairline grid, 2px lines, unified
hover crosshair, legend above the plot plus a label at the end of each line.
Colours follow the entity (S&P 500 is always blue, Treasuries always orange)
and use a palette chosen to stay readable for colour-blind viewers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

# Surfaces and ink
SURFACE = "#1a1a19"
PAGE = "#0d0d0d"
INK = "#f0efec"
INK_2 = "#c3c2b7"
MUTED = "#898781"
GRID = "#2c2c2a"
BASELINE = "#383835"

# Categorical slots (dark steps), in fixed order
BLUE, ORANGE, AQUA, YELLOW = "#3987e5", "#d95926", "#199e70", "#c98500"
SERIES = {"equity": BLUE, "treasury": ORANGE}
NAMES = {"equity": "S&P 500", "treasury": "US Treasuries"}
WINDOW_COLORS = {"1y": BLUE, "3y": ORANGE, "10y": AQUA}
BOX_COLORS = {
    "g_up__pi_down": BLUE,      # goldilocks
    "g_up__pi_up": ORANGE,      # reflation / overheating
    "g_down__pi_down": AQUA,    # disinflationary slowdown
    "g_down__pi_up": YELLOW,    # stagflation
}
# Diverging scale for the heatmap: red (negative) -> gray (zero) -> blue (positive)
DIVERGING = [[0.0, "#e66767"], [0.5, BASELINE], [1.0, BLUE]]

FONT = "system-ui, -apple-system, Segoe UI, sans-serif"

RANGE_BUTTONS = [
    dict(count=1, label="1Y", step="year", stepmode="backward"),
    dict(count=3, label="3Y", step="year", stepmode="backward"),
    dict(count=5, label="5Y", step="year", stepmode="backward"),
    dict(count=10, label="10Y", step="year", stepmode="backward"),
    dict(step="all", label="All"),
]


def _layout(fig: go.Figure, title: str, height: int = 420, yfmt: str | None = None,
            range_buttons: bool = True) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=16, color=INK)),
        height=height,
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, color=INK_2, size=12),
        margin=dict(l=56, r=150, t=72, b=40),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=PAGE, bordercolor=BASELINE, font=dict(color=INK, family=FONT)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                    bgcolor="rgba(0,0,0,0)", font=dict(color=INK_2)),
    )
    fig.update_xaxes(showgrid=False, linecolor=BASELINE, tickcolor=BASELINE,
                     tickfont=dict(color=MUTED), showspikes=True, spikemode="across",
                     spikecolor=MUTED, spikethickness=1, spikedash="dot")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=BASELINE,
                     tickfont=dict(color=MUTED), tickformat=yfmt)
    if range_buttons:
        fig.update_xaxes(rangeselector=dict(
            buttons=RANGE_BUTTONS, bgcolor=PAGE, activecolor=BASELINE,
            font=dict(color=INK_2), x=0, y=1.0, yanchor="bottom"))
    return fig


def _end_label(fig: go.Figure, series: pd.Series, text: str, color: str, fmt: str,
               row: int | None = None) -> None:
    """Direct label at the last point of a line, in ink colour next to a coloured dot."""
    s = series.dropna()
    if s.empty:
        return
    kwargs = dict(row=row, col=1) if row else {}
    fig.add_trace(go.Scatter(
        x=[s.index[-1]], y=[s.iloc[-1]], mode="markers+text",
        marker=dict(color=color, size=8, line=dict(color=SURFACE, width=2)),
        text=[f" {text} {s.iloc[-1]:{fmt}}"], textposition="middle right",
        textfont=dict(color=INK, size=11), showlegend=False, hoverinfo="skip",
        cliponaxis=False), **kwargs)


def _zero_line(fig: go.Figure, **kwargs) -> None:
    fig.add_hline(y=0, line=dict(color=MUTED, width=1, dash="dash"), **kwargs)


# --------------------------------------------------------------------------
# Mini-project A
# --------------------------------------------------------------------------
def price_chart(closes: pd.Series, title: str = "S&P 500 - daily close") -> go.Figure:
    """One price series with a soft fill; decimals adapt to the price level (FX vs index)."""
    level = float(closes.abs().median())
    fmt = ".4f" if level < 20 else (".2f" if level < 1000 else ",.0f")
    fig = go.Figure(go.Scatter(
        x=closes.index, y=closes.values, name=title.split(" - ")[0],
        line=dict(color=BLUE, width=2), fill="tozeroy", fillcolor="rgba(57,135,229,0.10)",
        hovertemplate=f"%{{y:{fmt}}}<extra></extra>"))
    lo, hi = closes.min(), closes.max()
    fig.update_yaxes(range=[lo - (hi - lo) * 0.08, hi + (hi - lo) * 0.05])
    _end_label(fig, closes, "", BLUE, fmt)
    fig = _layout(fig, title, height=380, yfmt=fmt, range_buttons=False)
    fig.update_layout(showlegend=False)
    return fig


PALETTE = [BLUE, ORANGE, AQUA, YELLOW, "#d55181", "#0ca30c", "#9085e9", "#e66767"]


def rebased_chart(closes: pd.DataFrame, names: dict[str, str]) -> go.Figure:
    """Prices rebased to 100 at the start of the window, one line per ticker."""
    fig = go.Figure()
    for i, col in enumerate(closes.columns[:8]):  # at most 8 distinct colours
        s = closes[col].dropna()
        if s.empty:
            continue
        rebased = s / s.iloc[0] * 100
        color = PALETTE[i]
        fig.add_trace(go.Scatter(x=rebased.index, y=rebased, name=names.get(col, col),
                                 line=dict(color=color, width=2),
                                 hovertemplate="%{y:.1f}"))
        _end_label(fig, rebased, names.get(col, col), color, ".0f")
    fig.add_hline(y=100, line=dict(color=MUTED, width=1, dash="dash"))
    return _layout(fig, "Performance, rebased to 100", height=420, yfmt=".0f",
                   range_buttons=False)


def lines_chart(df: pd.DataFrame, title: str, yfmt: str = ".2f", unit: str = "",
                zero: bool = False, height: int = 340, colors: list[str] | None = None,
                end_fmt: str = ".2f") -> go.Figure:
    """Several series on one axis (same unit), labelled at their last point."""
    fig = go.Figure()
    colors = colors or PALETTE
    for i, col in enumerate(df.columns):
        s = df[col].dropna()
        fig.add_trace(go.Scatter(x=s.index, y=s, name=col, line=dict(color=colors[i], width=2),
                                 hovertemplate=f"%{{y:{yfmt}}}{unit}"))
        _end_label(fig, s, col, colors[i], end_fmt)
    if zero:
        _zero_line(fig)
    return _layout(fig, title, height=height, yfmt=yfmt, range_buttons=False)


def yield_curve_chart(curves: dict[str, pd.Series], maturities: dict[str, float]) -> go.Figure:
    """US Treasury curve on several dates; x is maturity (log scale), labels are tenors."""
    fig = go.Figure()
    styles = [dict(color=BLUE, width=2.5), dict(color=ORANGE, width=1.8, dash="dot"),
              dict(color=MUTED, width=1.8, dash="dash")]
    for (name, curve), style in zip(curves.items(), styles):
        x = [maturities[t] for t in curve.index]
        fig.add_trace(go.Scatter(
            x=x, y=curve.values, name=name, mode="lines+markers", line=style,
            marker=dict(size=7 if style["color"] == BLUE else 5, color=style["color"],
                        line=dict(color=SURFACE, width=1.5)),
            customdata=list(curve.index),
            hovertemplate="%{customdata}: %{y:.2f}%<extra>" + name + "</extra>"))
    fig = _layout(fig, "US Treasury yield curve", height=360, yfmt=".2f", range_buttons=False)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(type="log", tickvals=list(maturities.values()),
                     ticktext=list(maturities.keys()), showspikes=False)
    fig.update_yaxes(ticksuffix="%")
    return fig


def hbar_chart(values: pd.Series, title: str, suffix: str = "%",
               highlight: str | None = None, height: int | None = None) -> go.Figure:
    """Horizontal bars sorted by value (one colour, the highlighted bar in orange)."""
    v = values.dropna().sort_values()
    colors = [ORANGE if k == highlight else BLUE for k in v.index]
    fig = go.Figure(go.Bar(
        x=v.values, y=list(v.index), orientation="h", marker=dict(color=colors),
        text=[f"{x:.2f}{suffix}" for x in v.values], textposition="outside",
        textfont=dict(color=INK, size=11), cliponaxis=False,
        hovertemplate="%{y}: %{x:.2f}" + suffix + "<extra></extra>"))
    fig = _layout(fig, title, height=height or max(260, 26 * len(v) + 80),
                  range_buttons=False)
    fig.update_layout(hovermode="closest", bargap=0.35, margin=dict(l=130, r=60, t=56, b=30))
    fig.update_xaxes(showgrid=True, gridcolor=GRID, ticksuffix=suffix, showspikes=False)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)", tickfont=dict(color=INK_2), showspikes=False)
    return fig


def carry_scatter(df: pd.DataFrame) -> go.Figure:
    """Each currency: policy-rate differential vs USD (x) against its move vs USD (y)."""
    fig = go.Figure(go.Scatter(
        x=df["carry"], y=df["move"] * 100, mode="markers+text", text=df["ccy"],
        textposition="top center", textfont=dict(color=INK, size=11),
        marker=dict(size=13, color=[BLUE if m >= 0 else "#e66767" for m in df["move"]],
                    line=dict(color=SURFACE, width=2)),
        customdata=df[["name"]].values,
        hovertemplate=("<b>%{customdata[0]}</b><br>Rate differential vs USD: %{x:+.2f} pp"
                       "<br>Move vs USD: %{y:+.2f}%<extra></extra>")))
    fig.add_hline(y=0, line=dict(color=MUTED, width=1, dash="dash"))
    fig.add_vline(x=0, line=dict(color=MUTED, width=1, dash="dash"))
    fig = _layout(fig, "Carry vs performance (currency vs USD)", height=420,
                  range_buttons=False)
    fig.update_layout(hovermode="closest", margin=dict(l=56, r=24, t=56, b=48))
    fig.update_xaxes(title=dict(text="Policy-rate differential vs USD (pp)",
                                font=dict(color=MUTED, size=11)), showspikes=False,
                     showgrid=True, gridcolor=GRID, zeroline=False)
    fig.update_yaxes(title=dict(text="Currency move vs USD (%)", font=dict(color=MUTED, size=11)),
                     ticksuffix="%", showspikes=False)
    return fig


def world_map(table: pd.DataFrame, column: str, label: str, is_level: bool,
              selected: str | None = None) -> go.Figure:
    """Choropleth of the covered countries; click a country to select it.

    Changes use a diverging red-gray-blue scale centred on zero; yield levels a
    one-hue blue scale."""
    data = table.dropna(subset=[column])
    values = data[column] * (1 if is_level else 100)
    if is_level:  # one hue, dark (low) to light (high)
        scale = [[0, "#123055"], [0.5, "#2a78d6"], [1, "#9ec5f4"]]
        zmid, zmin, zmax, fmt, tickfmt = None, float(values.min()), float(values.max()), ".2f", ".1f"
    else:  # diverging around zero, dark neutral middle so small moves stay quiet
        limit = float(np.nanpercentile(np.abs(values), 90)) or 1.0
        scale = [[0, "#e66767"], [0.3, "#8a3b3b"], [0.5, "#2e2e2c"], [0.7, "#24507f"],
                 [1, "#5598e7"]]
        zmid, zmin, zmax, fmt, tickfmt = 0.0, -limit, limit, "+.2f", "+.0f"
    hover = (f"<b>%{{customdata[0]}}</b><br>{label}: <b>%{{customdata[2]:{fmt}}}%</b>"
             "<br><span style='color:#898781'>%{customdata[1]} · click to open</span>"
             "<extra></extra>")
    custom = np.stack([data["country"], data["index"], values], axis=-1)
    fig = go.Figure(go.Choropleth(
        locations=data["iso3"], z=values, zmid=zmid, zmin=zmin, zmax=zmax, colorscale=scale,
        customdata=custom, hovertemplate=hover,
        marker=dict(line=dict(color="#111110", width=0.5)),
        colorbar=dict(orientation="h", x=0.0, xanchor="left", y=0.02, yanchor="bottom",
                      len=0.32, thickness=6, outlinewidth=0, tickformat=tickfmt,
                      ticksuffix="%", tickfont=dict(color=MUTED, size=10),
                      title=dict(text=label, side="top", font=dict(color=MUTED, size=10)))))
    if selected:  # outline of the open country
        fig.add_trace(go.Choropleth(
            locations=[selected], z=[0], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            showscale=False, marker=dict(line=dict(color=INK, width=2)), hoverinfo="skip"))
    # Clickable dot at each country's centre: Streamlit receives clicks on markers,
    # not on choropleth areas. Small and quiet; the open country gets a ring.
    fig.add_trace(go.Scattergeo(
        locations=data["iso3"], locationmode="ISO-3", mode="markers", customdata=custom,
        marker=dict(size=8, color="rgba(240,239,236,0.85)", line=dict(color="#111110", width=1.5)),
        hovertemplate=hover, selected=dict(marker=dict(opacity=1)),
        unselected=dict(marker=dict(opacity=1)), showlegend=False))
    if selected in set(data["iso3"]):
        fig.add_trace(go.Scattergeo(
            locations=[selected], locationmode="ISO-3", mode="markers", hoverinfo="skip",
            marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(color=INK, width=2)),
            showlegend=False))
    fig.update_geos(
        projection_type="natural earth", showframe=False, showcoastlines=False,
        showland=True, landcolor="#232321", showocean=True, oceancolor=SURFACE,
        showlakes=False, showcountries=True, countrycolor="#111110", countrywidth=0.5,
        bgcolor=SURFACE, lataxis_range=[-55, 82])
    # dragmode "pan" + scroll zoom; uirevision keeps the zoom when the page reruns
    fig.update_layout(height=370, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor=SURFACE,
                      font=dict(family=FONT, color=INK_2), dragmode="pan",
                      clickmode="event+select", uirevision="world-map",
                      hoverlabel=dict(bgcolor=PAGE, bordercolor=BASELINE,
                                      font=dict(color=INK, family=FONT, size=12)))
    return fig


# --------------------------------------------------------------------------
# Mini-project B
# --------------------------------------------------------------------------
def cumulative_chart(cumulative: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for col, color in SERIES.items():
        fig.add_trace(go.Scatter(
            x=cumulative.index, y=cumulative[col], name=NAMES[col],
            line=dict(color=color, width=2), hovertemplate="%{y:.3f}"))
        _end_label(fig, cumulative[col], NAMES[col], color, ".2f")
    _zero_line(fig)
    return _layout(fig, "Cumulative log returns", yfmt=".1f")


def drawdown_chart(drawdowns: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for col, color in SERIES.items():
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        fig.add_trace(go.Scatter(
            x=drawdowns.index, y=drawdowns[col], name=NAMES[col],
            line=dict(color=color, width=1.5), fill="tozeroy",
            fillcolor=f"rgba({r},{g},{b},0.18)", hovertemplate="%{y:.1%}"))
    for col, color in SERIES.items():  # mark each asset's worst drawdown
        s = drawdowns[col]
        fig.add_annotation(x=s.idxmin(), y=s.min(), text=f"{NAMES[col]} {s.min():.0%}",
                           showarrow=True, arrowcolor=MUTED, arrowhead=0, ax=40, ay=20,
                           font=dict(color=INK, size=11), bgcolor=PAGE)
    return _layout(fig, "Drawdowns (wealth / running peak - 1)", height=320, yfmt=".0%")


def rolling_chart(log_returns: pd.DataFrame, metric: str) -> go.Figure:
    """metric: 'return' (annualised mean), 'vol' (annualised std) or 'corr' (equity-Treasury)."""
    equity, treasury = log_returns["equity"], log_returns["treasury"]
    titles = {"return": "Rolling equity return (annualised)",
              "vol": "Rolling equity volatility (annualised)",
              "corr": "Rolling equity-Treasury correlation"}
    fig = go.Figure()
    for label, w in [("1y", 252), ("3y", 756), ("10y", 2520)]:
        if metric == "return":
            s = equity.rolling(w).mean() * 252
        elif metric == "vol":
            s = equity.rolling(w).std() * np.sqrt(252)
        else:
            s = equity.rolling(w).corr(treasury)
        fmt = ".2f" if metric == "corr" else ".1%"
        fig.add_trace(go.Scatter(x=s.index, y=s, name=label,
                                 line=dict(color=WINDOW_COLORS[label], width=2 if label != "1y" else 1.5),
                                 hovertemplate=f"%{{y:{fmt}}}"))
        _end_label(fig, s, label, WINDOW_COLORS[label], fmt)
    if metric != "vol":
        _zero_line(fig)
    return _layout(fig, titles[metric], height=340, yfmt=".2f" if metric == "corr" else ".0%")


# --------------------------------------------------------------------------
# Mini-project C
# --------------------------------------------------------------------------
def map_b_timeline(boxes: pd.Series) -> go.Figure:
    """One row per box; a bar covers every stretch of days spent in that box."""
    labeled = boxes.dropna()
    change = labeled.ne(labeled.shift()).cumsum()
    runs = labeled.groupby(change).agg(["first"]).assign(
        start=labeled.index.to_series().groupby(change.values).first().values,
        end=labeled.index.to_series().groupby(change.values).last().values)
    fig = go.Figure()
    for box, color in BOX_COLORS.items():
        r = runs[runs["first"] == box]
        duration_ms = (r["end"] - r["start"] + pd.Timedelta(days=1)).dt.total_seconds() * 1000
        fig.add_trace(go.Bar(
            base=r["start"], x=duration_ms, y=[box] * len(r), orientation="h", name=box,
            marker=dict(color=color, line=dict(width=0)),
            customdata=np.stack([r["start"].dt.strftime("%Y-%m-%d"),
                                 r["end"].dt.strftime("%Y-%m-%d")], axis=-1),
            hovertemplate=f"<b>{box}</b><br>%{{customdata[0]}} -> %{{customdata[1]}}<extra></extra>"))
    fig.update_xaxes(type="date")
    fig = _layout(fig, "Map B regime over time", height=300, range_buttons=False)
    fig.update_layout(hovermode="closest", showlegend=False, bargap=0.35,
                      margin=dict(l=120, r=24, t=56, b=40))
    fig.update_yaxes(categoryorder="array", categoryarray=list(BOX_COLORS)[::-1],
                     tickfont=dict(color=INK_2), gridcolor="rgba(0,0,0,0)")
    return fig


def excess_heatmap(table: pd.DataFrame) -> go.Figure:
    """Boxes x assets, mean excess vs cash (annualised); diverging around zero."""
    limit = float(np.nanmax(np.abs(table.values))) or 1.0
    text = [[("" if pd.isna(v) else f"{v:+.1%}") for v in row] for row in table.values]
    fig = go.Figure(go.Heatmap(
        z=table.values, x=list(table.columns), y=list(table.index), colorscale=DIVERGING,
        zmin=-limit, zmax=limit, text=text, texttemplate="%{text}",
        textfont=dict(color=INK, size=12), xgap=2, ygap=2,
        colorbar=dict(tickformat=".0%", outlinewidth=0, tickfont=dict(color=MUTED)),
        hovertemplate="%{y} - %{x}: %{z:+.2%}<extra></extra>"))
    fig = _layout(fig, "Mean excess return vs cash by box (annualised)", height=330,
                  range_buttons=False)
    fig.update_layout(hovermode="closest", margin=dict(l=120, r=24, t=56, b=40))
    fig.update_xaxes(side="top", showspikes=False, tickfont=dict(color=INK_2))
    fig.update_yaxes(showspikes=False, autorange="reversed", gridcolor="rgba(0,0,0,0)",
                     tickfont=dict(color=INK_2))
    return fig


# --------------------------------------------------------------------------
# Macro regime page (readable names, no internal codes)
# --------------------------------------------------------------------------
REGIME_ORDER = ["g_up__pi_down", "g_up__pi_up", "g_down__pi_down", "g_down__pi_up"]
REGIME_NAMES = {"g_up__pi_down": ("Goldilocks", "↑", "↓"),
                "g_up__pi_up": ("Reflation", "↑", "↑"),
                "g_down__pi_down": ("Disinflation", "↓", "↓"),
                "g_down__pi_up": ("Stagflation", "↓", "↑")}
ASSET_LABELS = {"spx_tr": "S&P 500", "ust_tr": "US Treasuries", "gold": "Gold",
                "copper": "Copper", "wheat": "Wheat", "crude": "Crude oil", "dxy": "US dollar"}


def regime_returns_heatmap(table: pd.DataFrame, current: str | None) -> go.Figure:
    """Rows = regimes (named, with arrows), columns = assets; average yearly return above
    cash. The current regime's row is outlined."""
    t = table.reindex(REGIME_ORDER)[[c for c in ASSET_LABELS if c in table.columns]] * 100
    rows = [f"<b>{REGIME_NAMES[b][0]}</b>   <span style='color:{MUTED}'>growth {REGIME_NAMES[b][1]}"
            f" · inflation {REGIME_NAMES[b][2]}</span>" for b in t.index]
    cols = [ASSET_LABELS[c] for c in t.columns]
    limit = float(np.nanpercentile(np.abs(t.values), 90)) or 1.0
    scale = [[0, "#c25454"], [0.35, "#5a3130"], [0.5, "#262624"], [0.65, "#1f3f66"],
             [1, "#3987e5"]]
    text = [[("" if pd.isna(v) else f"{v:+.1f}%") for v in row] for row in t.values]
    names = [REGIME_NAMES[b][0] for b in t.index]
    fig = go.Figure(go.Heatmap(
        z=t.values, x=cols, y=rows, zmid=0, zmin=-limit, zmax=limit, colorscale=scale,
        showscale=False, text=text, texttemplate="%{text}", xgap=4, ygap=4,
        textfont=dict(color=INK, size=13, family="JetBrains Mono, monospace"),
        customdata=[[n] * len(cols) for n in names],
        hovertemplate=("In <b>%{customdata}</b> periods, %{x} returned "
                       "<b>%{z:+.1f}%</b> a year above cash on average<extra></extra>")))
    if current in t.index:
        i = list(t.index).index(current)
        fig.add_shape(type="rect", xref="paper", x0=-0.005, x1=1.005, yref="y",
                      y0=i - 0.5, y1=i + 0.5, line=dict(color=INK, width=1.5),
                      fillcolor="rgba(0,0,0,0)", layer="above")
    fig.update_layout(height=330, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      margin=dict(l=10, r=10, t=36, b=10), font=dict(family=FONT, color=INK_2),
                      hoverlabel=dict(bgcolor=PAGE, bordercolor=BASELINE,
                                      font=dict(color=INK, family=FONT)))
    fig.update_xaxes(side="top", tickfont=dict(color=INK, size=12), showgrid=False,
                     fixedrange=True)
    fig.update_yaxes(autorange="reversed", tickfont=dict(color=INK, size=12), showgrid=False,
                     fixedrange=True, ticksuffix="  ")
    return fig


def regime_ribbon(boxes: pd.Series) -> go.Figure:
    """One colour strip through time: which regime the economy was in, day by day."""
    labeled = boxes.dropna()
    run_id = labeled.ne(labeled.shift()).cumsum()
    runs = pd.DataFrame({"box": labeled.groupby(run_id).first(),
                         "start": labeled.index.to_series().groupby(run_id.values).first().values,
                         "end": labeled.index.to_series().groupby(run_id.values).last().values})
    fig = go.Figure()
    for box in REGIME_ORDER:
        r = runs[runs["box"] == box]
        name = REGIME_NAMES[box][0]
        width = (r["end"] - r["start"] + pd.Timedelta(days=1)).dt.total_seconds() * 1000
        fig.add_trace(go.Bar(
            base=r["start"], x=width, y=["regime"] * len(r), orientation="h", name=name,
            marker=dict(color=BOX_COLORS[box], line=dict(width=0)),
            customdata=np.stack([r["start"].dt.strftime("%d %b %Y"),
                                 r["end"].dt.strftime("%d %b %Y"),
                                 ((r["end"] - r["start"]).dt.days // 7).astype(int)], axis=-1),
            hovertemplate=(f"<b>{name}</b><br>%{{customdata[0]}} → %{{customdata[1]}}"
                           "<br>%{customdata[2]} weeks<extra></extra>")))
    fig.update_layout(barmode="overlay", height=170, bargap=0.05, paper_bgcolor=SURFACE,
                      plot_bgcolor=SURFACE, margin=dict(l=10, r=10, t=40, b=30),
                      font=dict(family=FONT, color=INK_2), hovermode="closest",
                      legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                                  font=dict(color=INK_2), bgcolor="rgba(0,0,0,0)"),
                      hoverlabel=dict(bgcolor=PAGE, bordercolor=BASELINE,
                                      font=dict(color=INK, family=FONT)))
    end = runs["end"].max() + pd.Timedelta(days=10)
    fig.update_xaxes(type="date", showgrid=False, tickfont=dict(color=MUTED),
                     range=[end - pd.DateOffset(years=5), end],  # spells last ~2 months
                     rangeselector=dict(buttons=[
                         dict(count=1, label="1Y", step="year", stepmode="backward"),
                         dict(count=2, label="2Y", step="year", stepmode="backward"),
                         dict(count=5, label="5Y", step="year", stepmode="backward"),
                         dict(count=10, label="10Y", step="year", stepmode="backward"),
                         dict(step="all", label="All")],
                         bgcolor=PAGE, activecolor=BASELINE, font=dict(color=INK_2),
                         x=1, xanchor="right", y=1.04, yanchor="bottom"))
    fig.update_yaxes(visible=False, fixedrange=True)
    return fig


def prints_chart(periods: list[str], values: list[float], unit: str = "%") -> go.Figure:
    """Last first prints as bars; each bar coloured by its direction versus the one before."""
    colors = [MUTED] + [BLUE if v > p else "#e66767" for p, v in zip(values[:-1], values[1:])]
    arrows = [""] + ["↑" if v > p else "↓" for p, v in zip(values[:-1], values[1:])]
    fig = go.Figure(go.Bar(
        x=periods, y=values, marker=dict(color=colors, line=dict(width=0)),
        text=[f"{a} {v:.1f}" for a, v in zip(arrows, values)], textposition="outside",
        textfont=dict(color=INK_2, size=10), cliponaxis=False,
        hovertemplate="%{x}: %{y:.2f}" + unit + "<extra></extra>"))
    lo, hi = min(min(values), 0), max(values)
    fig.update_layout(height=210, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, bargap=0.35,
                      margin=dict(l=6, r=6, t=24, b=6), font=dict(family=FONT, color=INK_2),
                      showlegend=False, hoverlabel=dict(bgcolor=PAGE, bordercolor=BASELINE,
                                                        font=dict(color=INK, family=FONT)))
    fig.update_xaxes(tickfont=dict(color=MUTED, size=10), showgrid=False, fixedrange=True)
    fig.update_yaxes(visible=False, range=[lo - (hi - lo) * 0.05, hi + (hi - lo) * 0.2],
                     fixedrange=True)
    return fig


# --------------------------------------------------------------------------
# Macro blocks: category ribbon, waterfall, positioning history
# --------------------------------------------------------------------------
CURVE_REGIME_COLORS = {"Bull steepener": AQUA, "Bull flattener": BLUE,
                       "Bear steepener": ORANGE, "Bear flattener": YELLOW}


def category_ribbon(labels: pd.Series, colors: dict[str, str], years: int = 2) -> go.Figure:
    """One colour strip through time for a categorical daily series."""
    run_id = labels.ne(labels.shift()).cumsum()
    dates = labels.index.to_series()
    runs = pd.DataFrame({"label": labels.groupby(run_id).first(),
                         "start": dates.groupby(run_id.values).first().values,
                         "end": dates.groupby(run_id.values).last().values})
    fig = go.Figure()
    for name, color in colors.items():
        r = runs[runs["label"] == name]
        width = (r["end"] - r["start"] + pd.Timedelta(days=1)).dt.total_seconds() * 1000
        fig.add_trace(go.Bar(
            base=r["start"], x=width, y=["x"] * len(r), orientation="h", name=name,
            marker=dict(color=color, line=dict(width=0)),
            customdata=np.stack([r["start"].dt.strftime("%d %b %Y"),
                                 r["end"].dt.strftime("%d %b %Y")], axis=-1),
            hovertemplate=f"<b>{name}</b><br>%{{customdata[0]}} → %{{customdata[1]}}<extra></extra>"))
    end = runs["end"].max() + pd.Timedelta(days=5)
    fig.update_layout(barmode="overlay", height=150, bargap=0.05, paper_bgcolor=SURFACE,
                      plot_bgcolor=SURFACE, margin=dict(l=10, r=10, t=36, b=26),
                      font=dict(family=FONT, color=INK_2), hovermode="closest",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0,
                                  font=dict(color=INK_2), bgcolor="rgba(0,0,0,0)"),
                      hoverlabel=dict(bgcolor=PAGE, bordercolor=BASELINE,
                                      font=dict(color=INK, family=FONT)))
    fig.update_xaxes(type="date", showgrid=False, tickfont=dict(color=MUTED),
                     range=[end - pd.DateOffset(years=years), end])
    fig.update_yaxes(visible=False, fixedrange=True)
    return fig


def waterfall_chart(parts: pd.Series, total_label: str, title: str) -> go.Figure:
    """Contributions (in %) adding up to a total."""
    fig = go.Figure(go.Waterfall(
        x=list(parts.index) + [total_label], y=list(parts.values) + [parts.sum()],
        measure=["relative"] * len(parts) + ["total"],
        text=[f"{v:+.2f}%" for v in parts.values] + [f"{parts.sum():+.2f}%"],
        textposition="outside", textfont=dict(color=INK, size=11), cliponaxis=False,
        increasing=dict(marker=dict(color=BLUE)), decreasing=dict(marker=dict(color="#e66767")),
        totals=dict(marker=dict(color=INK_2)), connector=dict(line=dict(color=BASELINE, width=1)),
        hovertemplate="%{x}: %{y:+.2f}%<extra></extra>"))
    fig = _layout(fig, title, height=340, yfmt="+.1f", range_buttons=False)
    fig.update_layout(hovermode="closest", showlegend=False, margin=dict(l=48, r=24, t=56, b=40))
    fig.update_yaxes(ticksuffix="%", showspikes=False, rangemode="tozero")
    fig.update_xaxes(showspikes=False, tickfont=dict(color=INK_2))
    return fig


def positioning_chart(history: pd.DataFrame, label: str) -> go.Figure:
    """Weekly net positions of leveraged funds and asset managers for one contract."""
    fig = go.Figure()
    for col, name, color in [("lev_net", "Leveraged funds", ORANGE),
                             ("am_net", "Asset managers", BLUE)]:
        s = history.set_index("date")[col]
        fig.add_trace(go.Scatter(x=s.index, y=s, name=name, line=dict(color=color, width=2),
                                 hovertemplate="%{y:,.0f} contracts"))
        _end_label(fig, s, name, color, ",.0f")
    _zero_line(fig)
    return _layout(fig, f"{label}: net futures positions (contracts, weekly)", height=340,
                   yfmt=",.0f", range_buttons=False)
