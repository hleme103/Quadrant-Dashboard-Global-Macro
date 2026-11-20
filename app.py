"""Mini-project A - Streamlit S&P 500 monitor.

Run with:  uv run streamlit run app.py
"""

import pandas as pd
import streamlit as st
import yfinance as yf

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


st.title("S&P 500 monitor")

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
