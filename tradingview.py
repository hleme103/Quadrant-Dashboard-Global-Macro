"""TradingView widgets (official, free, no key) embedded in Streamlit.

Each function returns (html, height) for streamlit.components.v1.html.
Docs: https://www.tradingview.com/widget-docs/
"""

from __future__ import annotations

import json

EMBED = "https://s3.tradingview.com/external-embedding/embed-widget-{name}.js"

# Cross-asset strip: equities, rates, dollar, FX, commodities, vol, crypto
# Free widgets refuse many symbols (CME futures, TVC yields, CBOE VIX...): every symbol
# below was checked to display. The prefix is the data provider:
#   FOREXCOM / CAPITALCOM / OANDA = broker CFD quotes tracking the market,
#   FRED = official Federal Reserve data (daily, one-day lag), TVC = TradingView composite,
#   FX = FXCM quotes, BITSTAMP = exchange.
TICKER_TAPE = [
    ("FOREXCOM:SPXUSD", "S&P 500"),
    ("FOREXCOM:NSXUSD", "Nasdaq 100"),
    ("FOREXCOM:DJI", "Dow"),
    ("FRED:DGS2", "US 2Y"),
    ("FRED:DGS10", "US 10Y"),
    ("CAPITALCOM:DXY", "DXY"),
    ("FX:EURUSD", "EUR/USD"),
    ("FX:USDJPY", "USD/JPY"),
    ("TVC:GOLD", "Gold"),
    ("TVC:USOIL", "WTI"),
    ("CAPITALCOM:VIX", "VIX"),
    ("BITSTAMP:BTCUSD", "Bitcoin"),
]


def _widget(name: str, config: dict, height: int) -> tuple[str, int]:
    html = f"""
<div class="tradingview-widget-container" style="height:{height}px;width:100%">
  <div class="tradingview-widget-container__widget" style="height:100%;width:100%"></div>
  <script type="text/javascript" src="{EMBED.format(name=name)}" async>
  {json.dumps(config)}
  </script>
</div>
<style>html,body{{margin:0;height:100%;background:#0d0d0d}}</style>
"""
    return html, height


def ticker_tape() -> tuple[str, int]:
    return _widget("ticker-tape", {
        "symbols": [{"proName": s, "title": t} for s, t in TICKER_TAPE],
        "showSymbolLogo": True, "isTransparent": True, "displayMode": "adaptive",
        "colorTheme": "dark", "locale": "en",
    }, 76)


def advanced_chart(symbol: str = "FOREXCOM:SPXUSD", height: int = 560) -> tuple[str, int]:
    return _widget("advanced-chart", {
        "autosize": False, "width": "100%", "height": height - 8, "symbol": symbol, "interval": "D", "timezone": "Etc/UTC",
        "theme": "dark", "style": "1", "locale": "en", "backgroundColor": "#1a1a19",
        "gridColor": "rgba(44,44,42,1)", "allow_symbol_change": True,
        "calendar": False, "hide_volume": False, "support_host": "https://www.tradingview.com",
    }, height)


def economic_calendar(height: int = 560) -> tuple[str, int]:
    return _widget("events", {
        "colorTheme": "dark", "isTransparent": True, "width": "100%", "height": "100%",
        "locale": "en", "importanceFilter": "0,1",
        "countryFilter": "us,eu,gb,jp,cn,de,fr",
    }, height)


def stock_heatmap(height: int = 560) -> tuple[str, int]:
    return _widget("stock-heatmap", {
        "exchanges": [], "dataSource": "SPX500", "grouping": "sector", "blockSize": "market_cap_basic",
        "blockColor": "change", "locale": "en", "symbolUrl": "", "colorTheme": "dark",
        "hasTopBar": False, "isDataSetEnabled": False, "isZoomEnabled": True,
        "hasSymbolTooltip": True, "isMonoSize": False, "width": "100%", "height": "100%",
    }, height)


def market_overview(height: int = 520) -> tuple[str, int]:
    tabs = [
        ("Indices", [("FOREXCOM:SPXUSD", "S&P 500"), ("FOREXCOM:NSXUSD", "Nasdaq 100"),
                     ("INDEX:DEU40", "DAX"), ("INDEX:CAC40", "CAC 40"), ("INDEX:NKY", "Nikkei")]),
        ("Rates", [("FRED:DGS2", "US 2Y"), ("FRED:DGS10", "US 10Y"), ("FRED:DGS30", "US 30Y")]),
        ("FX", [("CAPITALCOM:DXY", "DXY"), ("FX:EURUSD", "EUR/USD"), ("FX:USDJPY", "USD/JPY"),
                ("FX:GBPUSD", "GBP/USD"), ("FX_IDC:USDCNY", "USD/CNY")]),
        ("Commodities", [("TVC:GOLD", "Gold"), ("TVC:SILVER", "Silver"), ("TVC:USOIL", "WTI"),
                         ("TVC:UKOIL", "Brent"), ("OANDA:XCUUSD", "Copper")]),
    ]
    return _widget("market-overview", {
        "colorTheme": "dark", "dateRange": "12M", "showChart": True, "locale": "en",
        "isTransparent": True, "showSymbolLogo": True, "width": "100%", "height": "100%",
        "plotLineColorGrowing": "#3987e5", "plotLineColorFalling": "#e66767",
        "gridLineColor": "rgba(44,44,42,1)", "scaleFontColor": "#898781",
        "tabs": [{"title": t, "symbols": [{"s": s, "d": d} for s, d in syms]} for t, syms in tabs],
    }, height)
