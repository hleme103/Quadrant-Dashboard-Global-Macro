"""Mini-project B - Session 5 - Equity-Treasury path.

Loads equity and US Treasury daily closes, computes log returns, and saves
the three target pictures in figures/:
    cum_log_returns.png   - Figure 1: cumulative log returns
    drawdowns.png         - Figure 2: cumulative log returns + drawdowns
    rolling_metrics.png   - Figure 3: rolling return / vol / correlation

The functions below are also used by the Streamlit app (app.py).

Run with (from the project folder):
    uv run python course/mini_project_b.py          # yfinance ES=F / ZN=F from 2000-09 (handout rebuild)
    uv run python course/mini_project_b.py --csv    # course file data/es_zn_closes.csv from 1994
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent  # project root
COURSE_CSV = ROOT / "data" / "es_zn_closes.csv"
FIGURES_DIR = ROOT / "figures"

LABELS = {"equity": "S&P 500", "treasury": "US Treasuries"}
WINDOWS = [("1y", 252), ("3y", 3 * 252), ("10y", 10 * 252)]


def load_prices(use_csv: bool) -> pd.DataFrame:
    """Daily closes with two columns: equity, treasury."""
    if use_csv:
        return pd.read_csv(COURSE_CSV, parse_dates=["Date"], index_col="Date")
    prices = yf.download(
        ["ES=F", "ZN=F"], start="2000-09-01", progress=False, auto_adjust=True
    )["Close"].dropna()
    return prices.rename(columns={"ES=F": "equity", "ZN=F": "treasury"})


def compute_paths(prices: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (log returns, cumulative log returns, drawdowns)."""
    # r_t = ln(P_t / P_{t-1}); cumulative path = sum of r
    log_returns = np.log(prices / prices.shift(1)).dropna()
    cumulative = log_returns.cumsum()
    # Drawdown = wealth / running peak - 1, with wealth = exp(sum r)
    wealth = np.exp(cumulative)
    drawdowns = wealth / wealth.cummax() - 1
    return log_returns, cumulative, drawdowns


def summary_stats(log_returns: pd.DataFrame, cumulative: pd.DataFrame,
                  drawdowns: pd.DataFrame) -> pd.DataFrame:
    """Annualised mean (x252), vol (x sqrt 252), final cumulative log return, max drawdown."""
    stats = pd.DataFrame({
        "Cumulative log return": cumulative.iloc[-1],
        "Ann. mean": log_returns.mean() * 252,
        "Ann. vol": log_returns.std() * np.sqrt(252),
        "Max drawdown": drawdowns.min(),
    })
    return stats.rename(index=LABELS).rename_axis(None)


def format_years(ax) -> None:
    """One tick per year, labels rotated like the target plots."""
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")


def plot_cumulative(ax, cumulative: pd.DataFrame) -> None:
    for col, label in LABELS.items():
        ax.plot(cumulative.index, cumulative[col], label=label)
    ax.axhline(0, ls="--", color="black")
    ax.set_title("Cumulative log returns")
    ax.set_ylabel("Log return")
    ax.grid(True)
    ax.legend()


def fig_cumulative(cumulative: pd.DataFrame):
    """Figure 1 - cumulative log returns."""
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    plot_cumulative(ax, cumulative)
    format_years(ax)
    fig.tight_layout()
    return fig


def fig_drawdowns(cumulative: pd.DataFrame, drawdowns: pd.DataFrame):
    """Figure 2 - cumulative log returns (top) and drawdowns (bottom)."""
    fig, axes = plt.subplots(
        2, 1, figsize=(8, 7), dpi=160, sharex=True, gridspec_kw={"height_ratios": [4, 1]}
    )
    plot_cumulative(axes[0], cumulative)
    for col, label in LABELS.items():
        axes[1].plot(drawdowns.index, drawdowns[col], label=label)
    axes[1].set_title("Drawdowns")
    axes[1].set_ylabel("Drawdown")
    axes[1].grid(True)
    axes[1].legend()
    format_years(axes[1])
    fig.tight_layout()
    return fig


def fig_rolling(log_returns: pd.DataFrame):
    """Figure 3 - rolling equity return, equity vol, equity-Treasury correlation."""
    equity, treasury = log_returns["equity"], log_returns["treasury"]
    fig, axes = plt.subplots(3, 1, figsize=(8, 7), dpi=160, sharex=True)
    for label, w in WINDOWS:
        axes[0].plot(equity.rolling(w).mean() * 252, label=label)
        axes[1].plot(equity.rolling(w).std() * np.sqrt(252), label=label)
        axes[2].plot(equity.rolling(w).corr(treasury), label=label)
    axes[0].set_title("Rolling equity return")
    axes[0].axhline(0, ls="--", color="black")
    axes[1].set_title("Rolling equity vol")
    axes[2].set_title("Rolling equity-Treasury corr")
    axes[2].axhline(0, ls="--", color="black")
    for ax in axes:
        ax.legend()
        ax.grid(True)
    format_years(axes[2])
    fig.tight_layout()
    return fig


def main() -> None:
    use_csv = "--csv" in sys.argv
    prices = load_prices(use_csv)
    log_returns, cumulative, drawdowns = compute_paths(prices)

    first, last = log_returns.index[0], log_returns.index[-1]
    print(f"Source: {'es_zn_closes.csv' if use_csv else 'yfinance ES=F / ZN=F'}")
    print(f"Log returns: {len(log_returns)} days, {first:%Y-%m-%d} -> {last:%Y-%m-%d}")
    print(summary_stats(log_returns, cumulative, drawdowns).round(3))

    FIGURES_DIR.mkdir(exist_ok=True)
    fig_cumulative(cumulative).savefig(FIGURES_DIR / "cum_log_returns.png")
    fig_drawdowns(cumulative, drawdowns).savefig(FIGURES_DIR / "drawdowns.png")
    fig_rolling(log_returns).savefig(FIGURES_DIR / "rolling_metrics.png")
    print("Saved in figures/: cum_log_returns.png, drawdowns.png, rolling_metrics.png")


if __name__ == "__main__":
    main()
