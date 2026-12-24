# Inflation Forecasting: supermarket price-change days

On which days do supermarkets change their prices? An analysis of daily web-scraped prices from 16 Turkish chains,
built on [InflationResearchStudy](https://github.com/urazkagangunes/InflationResearchStudy) ("A CPI-Weighted
Web-Based Price Index for Monitoring Inflation and Cost of Living in Türkiye").

**Report:** [docs/analysis.md](docs/analysis.md)

Main findings:

- Chains have no shared price-change calendar. Weekly-flyer chains (A101, Migros) change prices on fixed weekdays,
  start-of-month chains (Gürmar, Kim) on the 1st.
- Weekday rules hold up in later months, day-of-month peaks do not.
- Sunday carries few changes: 14 % of days, 6.6 % of changes.

## Food inflation forecasting

ARIMA, VARIMA and GARCH on a daily food (COICOP 01) price index built from 24 chains' scraped prices.
**Report:** [docs/forecasting.md](docs/forecasting.md)

- Daily food inflation is a drift (≈ 1.3 % per month) plus noise, with a mild day-of-week effect.
- No robust cross-store lead–lag (VAR) and no volatility clustering (GARCH).
- ARIMA beats a random walk at 30 days, but not the historical mean.

## Monthly inflation, March–December 2026

Monthly average, 1st-to-1st and chained daily inflation from the daily index, next to the team's engine.
**Report:** [docs/daily_index.md](docs/daily_index.md)

## Layout

```
src/target_days/   change counting and day rules (calendar.py), data loader (stores.py),
                   rule comparison (evaluate.py), long-horizon test (long_horizon.py)
src/forecasting/   daily food index (build_index.py), models (models.py), pipeline (run.py)
src/store_weighted/ store-weighted two-stage Jevons used by the food index, plus its weights CSVs
src/daily_index/   monthly inflation for every month with two engines, plus the checks
src/upstream.py    where the upstream InflationResearchStudy checkout lives
docs/analysis.md   price-change days report
docs/forecasting.md food inflation forecasting report; docs/store_weighted/ prototype notes
reports/           figures and summary.json (tracked); CSV/pickle outputs (git-ignored)
```

## Run

```bash
uv sync
uv run python -m src.target_days.stores        # data/raw → data/processed/all_stores_*.parquet
uv run python -m src.target_days.evaluate
uv run python -m src.target_days.long_horizon
uv run python -m src.forecasting.run --rebuild  # food index + ARIMA/VARIMA/GARCH → reports/forecasting/
uv run python -m src.store_weighted.prototype_store_weighted   # → reports/store_weighted/
uv run python -m src.daily_index.daily_index_inflation         # → reports/daily_index/
```

Upstream code and data: clone the upstream repo to `data/raw/_upstream/` (or symlink a local checkout there, e.g.
`ln -s ~/path/to/InflationResearchStudy data/raw/_upstream`), or point `INFLATION_UPSTREAM` at it. `data/` is
git-ignored. The forecasting code imports `turkey_inflation.py` and `tuik_config.py` from that checkout.

The earlier Gürmar price-forecasting work (LightGBM, SARIMAX, foundation models) was archived and is no longer part
of the repo.
