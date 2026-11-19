# Daily scraped index (archived, not adapted)

Copied unchanged from InflationResearchStudy, branch `forecasting-setup` (commit e1f615cb2,
`Forecasting/Codes/00_DataPreparation/`), so the work is not lost. Not wired into this repo:
the paths still point at the upstream layout (`Forecasting/Datas/`, `Inflations/Codes/turkey_inflation.py`).

- `build_daily_index.py`: daily all-groups CPI-weighted index from the scraped prices
  (13 COICOP groups, not only food) → `daily_index.csv`
- `stationarity.py`: ADF / KPSS and ACF/PACF on that index → `stationarity_tests.csv`, `series.png`, `acf_pacf_total.png`
- `daily_index.csv`: snapshot of the index as built then

Known gaps in the daily index: Communication 2026-02-20..05-01 and Personal care until 04-21 missing at the start,
Clothing missing from 2026-10-05. The plan was regression-based imputation for these.

Overlaps with the daily food index on branch `food-inflation-forecasting` (src/forecasting/build_index.py).
To revive it, port the paths to `src/upstream.py` the same way that branch does.
