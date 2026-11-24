# ARIMA / SARIMA on monthly TÜİK inflation (statsmodels)

The "manual" route of the ARIMA/SARIMA work: orders are chosen by an explicit grid search with statsmodels'
`SARIMAX`, as a counterpart to the auto-arima (pmdarima) route. Data: official monthly CPI from CBRT EVDS,
not the scraped index.

## Data (`src/tuik/download_evds.py`)

Monthly series from EVDS (2003-01 .. 2026-10), saved to `data/processed/tuik_cpi_monthly.csv` (git-ignored,
regenerate with an `EVDS_API_KEY` in `.env`):

- TÜİK CPI 2025=100, general index and the 13 COICOP 2018 groups (back-cast by TÜİK to 2005)
- core indicators B and C, seasonally adjusted index, old 2003=100 index (from 2003)
- USD/TRY (monthly average), CBRT weighted average funding rate (from 2011)

The EVDS API moved to `https://evds3.tcmb.gov.tr/igmevdsms-dis/`.

## Exploration (`src/tuik/explore.py` → `reports/tuik_monthly/`)

- Log CPI needs **d = 2** over 2005–2026 (KPSS-based `ndiffs`): monthly inflation itself is not stationary
  because its level shifted in 2018 and 2021–24. Diff 1 + diff 12 is stationary for total, core B and core C.
- OCSB (`nsdiffs`) suggests **D = 0**; STL seasonal strength of monthly inflation is weak, **0.19**.
- PACF of monthly inflation has spikes at lags **1, 3 and 12**.

## Models (`src/statsmodels_models/arima_sarima.py` → `reports/statsmodels/start_<YYYY-MM>/`)

- Target: x = 100·Δlog CPI (total). Forecasts are reported as TÜİK-style % change.
- Grid: p, q ∈ 0..3, d ∈ {0, 1} on inflation (d = 1 or 2 on log CPI), P, Q ∈ 0..1, D = 0, s = 12;
  constant only when d = 0. AIC is compared only within the same (type, d) group; the top 3 per group are kept.
- Test: last 12 months (2025-11 .. 2026-10), rolling one-step forecasts, re-estimated every month.
  Baselines: naive (last month) and seasonal naive (same month last year).
- Residual checks on the training fit: Ljung-Box (12, 24), Jarque-Bera, ARCH-LM.

### Results (test window 2025-11 .. 2026-10, RMSE in percentage points of monthly inflation)

| Training start | Best SARIMA | RMSE | Best ARIMA | RMSE | Seasonal naive | Naive |
|---|---|---|---|---|---|---|
| 2005-02 | SARIMA(1,0,2)(1,0,1)12 | 0.94 | ARIMA(3,1,3) | 1.08 | **0.73** | 1.73 |
| 2019-01 | SARIMA(3,1,3)(0,0,1)12 | 1.02 | ARIMA(3,1,3) | 1.02 | **0.73** | 1.73 |

- **The seasonal naive forecast beats every model** on this window. All models clearly beat the naive one.
- On the long sample, seasonal terms help (0.94 vs 1.08) and low-order ARIMAs fail Ljung-Box at lag 12
  (p ≈ 0.01); on the 2019+ sample, seasonal terms add nothing.
- The best model is chosen on the test window, so its RMSE is slightly optimistic; compare the full
  `evaluation.csv` tables rather than only the winners.
- Next-12-month forecast (best 2005-02 model): monthly inflation 1.6–3.6 %, annual inflation ≈ 28–33 %,
  with wide 95 % intervals.

## Open

- Agree on the test window and the metric with the auto-arima route, so the tables are comparable.
- Why seasonal naive wins: likely the strong January/July price adjustments, which a single seasonal AR/MA
  term with D = 0 underweights. Worth trying D = 1 or calendar-month dummies (SARIMAX exog).

## Run

```bash
uv run python -m src.tuik.download_evds                 # needs EVDS_API_KEY in .env
uv run python -m src.tuik.explore
uv run python -m src.statsmodels_models.arima_sarima --start 2005-02
uv run python -m src.statsmodels_models.arima_sarima --start 2019-01
```
