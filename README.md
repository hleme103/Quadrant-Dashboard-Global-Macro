# Quadrant · Global Macro Desk

Personal global macro desk monitor built for the MSc FMI *Global Macro* course
(SKEMA, Fall 2026): returns and risk, cross-asset co-movement and the
growth-inflation regime, plus rates, FX, news and TradingView widgets.

## Run it

Everything runs through [uv](https://docs.astral.sh/uv/) from this folder.

```powershell
uv sync                              # create / update the environment
uv run streamlit run app.py          # open the app on http://localhost:8501
```

Course scripts (each also runs on its own):

```powershell
uv run python course/mini_project_b.py            # Mini-project B: saves 3 figures in figures/
uv run python course/mini_project_b.py --csv      # same, with the course file data/es_zn_closes.csv
uv run python course/growth_inflation_map.py      # Mini-project C: downloads data, prints Map B
uv run python course/growth_inflation_map.py --offline   # reuse data/*.csv
```

## Folders

| Path | What is inside |
|---|---|
| `app.py` | Entry point of the Streamlit app: header, alerts, top navigation |
| `quadrant/` | The app's code: data loaders (`markets`, `rates`, `fx`, `world`, `news`), charts, design (`ui`), shared blocks (`core`), TradingView widgets |
| `quadrant/views/` | One file per page: Dashboard, Rates, FX, Markets, Macro regime, Equity-Treasury, News, TradingView, Sources |
| `course/` | Course deliverables: Mini-project B (`mini_project_b.py`), Mini-project C (`growth_inflation_map.py`), Session 5 tutorial |
| `data/` | Course file `es_zn_closes.csv` and the Map B data snapshot (`prices.csv`, `releases.csv`) |
| `figures/` | Pictures saved by Mini-project B |
| `config/` | Settings saved by the app: watchlist, alerts, FX pairs |
| `docs/` | Course material, kept locally only (ignored by git, not published) |
| `.streamlit/` | Theme and server settings |
| `.env` | API keys (`FINNHUB_KEY`, optional `ANTHROPIC_API_KEY`), never committed |

Mini-project A (S&P 500 monitor) is the *Equity-Treasury* page of the app
(`quadrant/views/equity_treasury.py`), together with the charts of Mini-project B.

## Online version (Streamlit Community Cloud)

1. On [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, click
   **Create app**, pick this repository, branch `main`, main file `app.py`.
2. In **Advanced settings**, choose **Python 3.11** (the oldest version Community
   Cloud offers; the app is tested on 3.10 locally and on 3.11 with the exact packages
   pinned in `requirements.txt` / `uv.lock`) and paste the keys as secrets:
   ```toml
   FINNHUB_KEY = "..."
   ANTHROPIC_API_KEY = "..."   # optional
   ```
3. Every `git push` to `main` redeploys the app within a minute.

The online app starts from the default watchlist, alerts and FX pairs; changes made
there are lost when the app restarts. `requirements.txt` is generated from uv:
`uv export --format requirements-txt --no-hashes --no-emit-project --no-dev -o requirements.txt`.

**Keep-alive bot.** Community Cloud puts apps to sleep when nobody visits them for a
while. `.github/workflows/keep-alive.yml` opens the app every 5 hours with a headless
browser and wakes it if needed. Set the app address once in GitHub: *Settings ›
Secrets and variables › Actions › Variables* › `STREAMLIT_APP_URL`. It can also be
started by hand from the *Actions* tab (*Run workflow*). GitHub pauses scheduled
workflows after 60 days without any commit on the repository.

## Data sources

Yahoo Finance (prices), FRED / ALFRED - St. Louis Fed (yields, policy rates, first
prints of GDP and CPI), Finnhub and Google News (headlines), TradingView widgets.
The app's *Sources* page lists every series. Information only, not investment advice.
