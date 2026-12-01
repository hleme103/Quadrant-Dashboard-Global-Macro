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
    fig = go.Figure(go.Scatter(
        x=closes.index, y=closes.values, name="S&P 500", line=dict(color=BLUE, width=2),
        fill="tozeroy", fillcolor="rgba(57,135,229,0.10)",
        hovertemplate="%{y:,.2f}<extra></extra>"))
    lo, hi = closes.min(), closes.max()
    fig.update_yaxes(range=[lo - (hi - lo) * 0.08, hi + (hi - lo) * 0.05])
    _end_label(fig, closes, "", BLUE, ",.0f")
    return _layout(fig, title, height=380, yfmt=",.0f", range_buttons=False)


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
