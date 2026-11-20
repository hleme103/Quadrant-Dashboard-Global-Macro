"""Global macro desk monitor.

Mini-project A: S&P 500 level and trailing simple returns.
Mini-project B: equity-Treasury path (cumulative log returns, drawdowns, rolling metrics).

Run with:  uv run streamlit run app.py
"""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import yfinance as yf

import mini_project_b as mpb

TICKER = "^GSPC"

# Trailing windows, in calendar offsets (the handout allows calendar days).
WINDOWS = {
    "1M": pd.DateOffset(months=1),
    "3M": pd.DateOffset(months=3),
    "1Y": pd.DateOffset(years=1),
}


@st.cache_data(ttl=3600)
def load_closes(ticker: str) -> pd.Series:
    """Download ~2 years of daily closes for `ticker` with yfinance."""
    data = yf.download(ticker, period="2y", interval="1d", auto_adjust=False, progress=False)
    close = data["Close"]
    if isinstance(close, pd.DataFrame):  # yfinance returns MultiIndex columns
        close = close[ticker]
    return close.dropna()


def trailing_simple_return(closes: pd.Series, offset: pd.DateOffset) -> float:
    """(P_t / P_{t-k}) - 1, with P_{t-k} the last close on or before (latest date - offset)."""
    latest_date = closes.index[-1]
    past = closes.loc[: latest_date - offset]
    return closes.iloc[-1] / past.iloc[-1] - 1


@st.cache_data(ttl=3600)
def load_equity_treasury(use_csv: bool) -> pd.DataFrame:
    return mpb.load_prices(use_csv)


def show(fig) -> None:
    """Render a matplotlib figure, then free it."""
    st.pyplot(fig)
    plt.close(fig)


st.title("Global macro desk monitor")

# --- Mini-project A -------------------------------------------------------
st.header("S&P 500 monitor")

closes = load_closes(TICKER)
latest = closes.iloc[-1]
st.caption(f"{TICKER} - last close on {closes.index[-1]:%Y-%m-%d}")

st.metric("Latest level", f"{latest:,.2f}")

cols = st.columns(len(WINDOWS))
for col, (label, offset) in zip(cols, WINDOWS.items()):
    ret = trailing_simple_return(closes, offset)
    col.metric(f"{label} return", f"{ret:+.2%}")

st.subheader("Daily close")
st.line_chart(closes.loc[closes.index[-1] - pd.DateOffset(years=1):])

# --- Mini-project B -------------------------------------------------------
st.header("Equity-Treasury path")

source = st.radio(
    "Data source",
    ["yfinance ES=F / ZN=F (from 2000)", "Course file es_zn_closes.csv (from 1994)"],
    horizontal=True,
)
prices = load_equity_treasury(use_csv=source.startswith("Course"))
log_returns, cumulative, drawdowns = mpb.compute_paths(prices)
st.caption(
    f"{len(log_returns)} daily log returns, "
    f"{log_returns.index[0]:%Y-%m-%d} -> {log_returns.index[-1]:%Y-%m-%d}"
)

stats = mpb.summary_stats(log_returns, cumulative, drawdowns)
st.dataframe(
    stats.style.format({
        "Cumulative log return": "{:.3f}",
        "Ann. mean": "{:.2%}",
        "Ann. vol": "{:.2%}",
        "Max drawdown": "{:.2%}",
    })
)

st.subheader("Cumulative log returns")
show(mpb.fig_cumulative(cumulative))

st.subheader("Cumulative log returns and drawdowns")
show(mpb.fig_drawdowns(cumulative, drawdowns))

st.subheader("Rolling metrics (1y / 3y / 10y)")
show(mpb.fig_rolling(log_returns))
