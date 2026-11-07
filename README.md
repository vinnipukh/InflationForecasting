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

## Layout

```
src/target_days/   change counting and day rules (calendar.py), data loader (stores.py),
                   rule comparison (evaluate.py), long-horizon test (long_horizon.py)
docs/analysis.md   the report
reports/           store × day heatmap; evaluate.py writes its tables here (git-ignored)
```

## Run

```bash
uv sync
uv run python -m src.target_days.stores        # data/raw → data/processed/all_stores_*.parquet
uv run python -m src.target_days.evaluate
uv run python -m src.target_days.long_horizon
```

Raw data: clone the upstream repo to `data/raw/_upstream/`. `data/` is git-ignored.

The earlier Gürmar price-forecasting work (LightGBM, SARIMAX, foundation models) was archived and is no longer part
of the repo.
