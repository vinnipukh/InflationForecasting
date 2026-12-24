# Monthly inflation, two engines

Monthly inflation in Türkiye for every month of 2026 with scraped data, in %. Price files up to 22 December 2026.

## Daily-index engine

`src/daily_index/daily_index_inflation.py`, results in `reports/daily_index/daily_index_monthly.csv` and `daily_index_monthly_divisions.csv`.

| Month | Monthly average | 1st to 1st | Chained | Basket (average / chained) | Note |
|---|---|---|---|---|---|
| 2026-03 | 0.31 | 1.82 | 1.90 | 11 % / 44 % | chained and 1st-to-1st only; monthly average unusable |
| 2026-04 | 1.60 | 1.71 | 1.81 | 44 % / 52 % |  |
| 2026-05 | 1.27 | 1.66 | 1.67 | 52 % / 59 % |  |
| 2026-06 | 0.76 | -2.25 | -2.27 | 59 % / 59 % | scraping gap; do not use chained or 1st-to-1st |
| 2026-07 | -0.53 | -0.07 | 0.01 | 59 % / 59 % | scraping gap; do not use |
| 2026-08 | -0.83 | 1.09 | 1.08 | 59 % / 59 % | scraping gap; chained and 1st-to-1st weak, average unusable |
| 2026-09 | 2.51 | 2.42 | 2.37 | 59 % / 91 % |  |
| 2026-10 | 3.21 | 2.16 | 2.11 | 80 % / 80 % | 8 of 13 divisions |
| 2026-11 | 1.23 | 1.03 | 1.05 | 80 % / 100 % | average: 8 divisions; chained and 1st-to-1st: all 13 |
| 2026-12 | 0.49 | – | -0.05 | 100 % / 100 % | to 22 December, provisional |

- **Monthly average:** average price level of the month against the month before, as TÜİK defines it. Compare this one with TÜİK.
- **1st to 1st:** 1st of the next month against the 1st of the month (the windows of the ASYU 2026 paper).
- **Chained:** (1 + d1)(1 + d2)…(1 + dn) − 1, where d is the inflation of one day over all divisions. It covers the same days as 1st to 1st, so the two are nearly equal.

**Method.** Each store's prices are compared with its first day of the month, and those first days are chained month to month. Subclasses use a geometric mean and TÜİK weights. Clothing compares all listed items per 7-digit item. Stores are combined by number of branches and divisions by TÜİK weights. A division without enough data is left out and the weights are renormalised; it is never counted as 0 %.

**Limits.** Before September the data covers at most 59 % of the basket. October and November use the fixed store selection of the [December forecast](forecast_dec2026.md). Totals close to TÜİK partly come from division errors that cancel out.

## Team engine

The team's own engine, `turkey_inflation.py` in InflationResearchStudy, run for the same months by `src/daily_index/team_engine_months.py`. Results in `reports/daily_index/team_engine_monthly.csv`.

| Month | 1st to 1st, no rent | 1st to 1st, with rent | Monthly average, no rent | Monthly average, with rent |
|---|---|---|---|---|
| 2026-03 | 1.47 | 1.19 | 1.41 | 1.41 |
| 2026-04 | 2.35 | 1.48 | 2.33 | 1.97 |
| 2026-05 | 1.26 | 1.31 | 0.93 | 0.80 |
| 2026-06 | 1.97 | 1.97 | 1.65 | 1.49 |
| 2026-07 | -3.55 | -3.55 | -0.66 | -0.66 |
| 2026-08 | -1.54 | -1.54 | -0.34 | -0.34 |
| 2026-09 | 0.96 | 0.96 | 0.19 | 0.25 |
| 2026-10 | 0.69 | 0.79 | 0.99 | 0.87 |
| 2026-11 | 0.88 | 0.65 | 0.50 | 0.96 |
| 2026-12 | – | – | 0.65 | 0.68 |

The ASYU 2026 paper gives 2.00, 1.16 and 0.62 for March, April and May. With the current engine and data the same windows give 1.47, 2.35 and 1.26 (no rent). June to August fall in the scraping gap and are not reliable. Some months differ from the values stored in InflationResearchStudy, because the engine and the data changed after those were saved.

The two engines differ because the team engine gives every store the same weight and follows the same clothes over time.

## Checks

| Script | What it does | Result |
|---|---|---|
| `check_months.py` | Recalculates every month and all three measures with plain loops | largest difference below 0.0001 points |
| `check_raw_files.py` | Recalculates stores' month-to-month changes from the raw price files with separate code, all 13 divisions | 786 comparisons, largest difference 0.0003 points |

These show that the calculation is right, not that the scraped data is complete.

## Run

```bash
uv run python -m src.daily_index.daily_index_inflation --as-of 2026-12-22
uv run python -m src.daily_index.team_engine_months
uv run python -m src.daily_index.check_months 2026-12-22
uv run python -m src.daily_index.check_raw_files      # needs the links.csv files of build_index.py
```
