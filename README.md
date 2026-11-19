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

## ARIMA / SARIMA on monthly TÜİK inflation (statsmodels)

Grid-searched ARIMA and SARIMA (statsmodels) on official monthly CPI from CBRT EVDS.
**Report:** [docs/statsmodels.md](docs/statsmodels.md)

- Log CPI needs d = 2 over 2005–2026; seasonality is weak (D = 0, STL strength 0.19).
- Best SARIMA(1,0,2)(1,0,1)12 has one-step RMSE 0.94 on 2025-11..2026-10, but seasonal naive (0.73) beats every model.

## Layout

```
src/target_days/   change counting and day rules (calendar.py), data loader (stores.py),
                   rule comparison (evaluate.py), long-horizon test (long_horizon.py)
src/tuik/          EVDS download of monthly TÜİK CPI (download_evds.py), exploration (explore.py)
src/statsmodels_models/ grid-searched ARIMA / SARIMA with statsmodels (arima_sarima.py)
docs/analysis.md   the report
reports/           store × day heatmap; evaluate.py writes its tables here (git-ignored)
docs/statsmodels.md ARIMA / SARIMA report; figures in reports/tuik_monthly/, reports/statsmodels/ (CSVs git-ignored)
```

## Run

```bash
uv sync
uv run python -m src.target_days.stores        # data/raw → data/processed/all_stores_*.parquet
uv run python -m src.target_days.evaluate
uv run python -m src.target_days.long_horizon
uv run python -m src.tuik.download_evds          # needs EVDS_API_KEY in .env → data/processed/
uv run python -m src.tuik.explore                # → reports/tuik_monthly/
uv run python -m src.statsmodels_models.arima_sarima --start 2005-02   # → reports/statsmodels/
```

Raw data: clone the upstream repo to `data/raw/_upstream/`. `data/` is git-ignored.

The earlier Gürmar price-forecasting work (LightGBM, SARIMAX, foundation models) was archived and is no longer part
of the repo.
