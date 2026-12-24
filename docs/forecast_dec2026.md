# December 2026 Inflation Forecast, Trained on October–November Only

> **Run:** 2026-12-17. Scraped data up to 17 Dec 2026 (16 Dec for 02; a few stores end on 11 Dec).
> **Reproduce:** `uv run python -m src.forecasting.build_index --division all` (≈ 35 min), then
> `uv run python -m src.forecasting.forecast_dec` (≈ 2 min, deterministic). Outputs: `reports/forecast_dec/`.

## Summary

| | Forecast for December 2026 m/m | 80 % band | 95 % band | Drift benchmark |
|---|---|---|---|---|
| **Headline CPI (13 divisions, TÜİK weights)** | **+1.22 %** | 0.71 … 1.75 | 0.40 … 2.02 | +1.36 % |
| Food (01) | +1.22 % | −0.20 … 2.63 | −0.88 … 3.42 | +0.92 % |

The m/m change is defined as TÜİK defines it: the **December average price level against the November average**. On the ASYU paper's 1st-to-1st convention (1 Dec → 1 Jan), the headline forecast is +1.39 % (95 % band −0.08 … 2.91).

**Why October and November.** These are the best-covered months after the 2026 scraping gap. Eight divisions (80 % of the basket) were scraped throughout both, on 25–31 days in October. Five have no usable daily data before mid-October (first return: 06 on 14 Oct, 02 on 16 Oct, 10 and 11 on 18 Oct, 12 on 21 Oct). In November every division was scraped on at least 29 of 30 days. Short gaps are interpolated. The model is fitted **only** on the daily returns from 2 Oct to 1 Dec: 61 days for the eight divisions, 42–49 for the other five. December data is never used for fitting.

**How reliable are October and November, measured against TÜİK?**

| | Scraped (average method, 8 divisions) | TÜİK, same 8 divisions | TÜİK headline |
|---|---|---|---|
| October | **3.21 %** | **3.29 %** | 2.58 % |
| November | **1.23 %** | **1.32 %** | 1.11 % |

Over the 8 divisions with usable data (80 % of the basket; 02, 06, 10, 11 and 12 are left out), scraped inflation is within 0.1 pp of TÜİK in both months. **October rests on a thin September:** 07 and 09 were scraped on 10 of 30 days, 13 on 11 and 05 on 18; 09 is one store, and the September stores of 04 hold 10 % of its store weight. **All 13 divisions, 1 Nov → 1 Dec: 1.03 %** (TÜİK November, monthly averages: 1.11 %; 0.88 % with stores chosen month by month). Large differences cancel out there: 01 0.32 vs 2.24, 03 −1.49 vs 0.83, 06 2.51 vs 0.08, 11 2.75 vs 0.43, 13 4.79 vs 1.86. *(Corrected 24 Dec 2026. Earlier versions gave 2.57 % / 1.12 %: `wavg` counted divisions 02, 10 and 12 as 0 %. Then 2.73 % / 1.18 %: `avg_mom` still treated the days before the first data of 06 and 11 as unchanged prices. The same fix in the rehearsal moved it from 1.60 % to 1.61 %. The December forecast is not affected.)* Some of November's match comes from errors that cancel out: clothing reads too high (+6.0 % vs 0.83) and rent too low (housing −0.3 % vs 1.39, see §5). The divisions are noisier than the headline.

---

## 1. Method

**Stores.** Each division uses the stores in the upstream **daily audit** (`InflationItems/Logs/Audit/daily_audit_history.csv`: a successful file in the last 14 days).

The audit has one blind spot. It looks for files directly in a store's top folder, so it reports **Hepsiemlak (rent) as MISSING**, even though rent arrives in more than 70 city subfolders (`Hepsiemlak/<city>/`). Rent is 59 % of housing. The forecast therefore also counts a city subfolder of an audited store as collected daily if it has data in the last 14 days (`audit_folder_stores`). This adds only the Hepsiemlak cities; 38 of them pass the coverage rule.

A store must also have returns on at least 50 % of the training days; gaps of 45 days or less are interpolated, as in `build_index`. The stores' branch-count weights are **held fixed** over the whole window, so a store that disappears cannot create a level break.

**Scraper-break rule.** A store is removed if, in October or November, its median number of matched products falls below **half** of the neighbouring month's **and** it moves by more than **10 %** that month. A large price move that rests on a broken product list is a data problem, not inflation. Real repricings with a stable product list stay in: the EPDK LPG tariff (+22 %), Kablonet (+24 %), the clothing new season. Removed:

| Division | Store | Evidence |
|---|---|---|
| 01 Food | Tarım Kredi Kooperatif | scraper switched from `tkkoop_` to `tarimkredi_` files on 4 Nov: 2,648 → 92 matched products, Nov "−17.9 %" |
| 13 Personal care | Watsons | file frozen from 2 Oct: 7,751 → 3,145 products, exactly +37.94 % on every day of October, then 0.00 % every day |
| 03 Clothing | Defacto, Koton, LC Waikiki, Loft | the October product list matched only 107–667 items, against thousands in November; Nov moves −20 % … +14 % |

A101 and Macrocenter were **not** removed. From November their files are just named differently (`a101_…` instead of `a101_kapida_…`).

**Model** (`src/forecasting/models.py`, per division):
- ADF/KPSS: daily returns are I(0), so ARIMA is fitted on returns with d = 0, i.e. ARIMA(p,1,q) on the log level.
- ARIMA grid with p, q ≤ 2, chosen by **BIC**. A weekly AR term is added only if the lag-7 ACF is outside ±1.96/√n.
- Ljung–Box on the residuals.
- ARCH-LM; GARCH is fitted only if it rejects.
- Divisions with more than 80 % zero-return days (tariffs, fees) use an iid bootstrap of the training returns instead.

**Forecast.** For each division:
1. Simulate 2,000 daily paths from 1 Dec.
2. Convert each path into a December average level and divide by the observed November average.
3. Take the mean and percentiles as the forecast and its bands.

The headline combines the division paths draw by draw with the **TÜİK 2026 basket weights**, so its bands are joint.

## 2. Model selection and diagnostics

- **BIC chooses ARIMA(0,0,0), drift plus noise, in 8 of 13 divisions.** The rest:
  - food: ARIMA(0,0,0)(1,0,0)₇, a weekly AR term;
  - housing: ARIMA(1,0,0);
  - transport and restaurants: ARIMA(0,0,1), one MA term;
  - insurance: bootstrap (step-like).
- **Diagnostics.** Ljung–Box p > 0.05 for every division. ARCH-LM does not reject anywhere (p ≥ 0.5), so GARCH is not used. This matches the full-sample study in `docs/forecasting.md`.
- **What this means.** With at most 61 days of data, the honest forecast is "recent drift ± uncertainty". ARIMA adds little to the drift benchmark: headline 1.22 % vs 1.36 %.
- **Food VAR / VARMA cross-check:**
  - inputs: A101, Şok, Migros and Hakmar, the top-weight stores with complete rows (37 days);
  - all lag criteria choose p = 0, so there are no cross-store dynamics;
  - VAR(1) gives +0.16 % and VARMA(1,1) +0.78 % for December, on the 1st-to-1st basis.

## 3. Results by division

| Div | Stores | Weight kept | Model | Oct scraped / TÜİK | Nov scraped / TÜİK | **Dec forecast** | 95 % band |
|---|---|---|---|---|---|---|---|
| 01 Food | 21 | 86 % | ARIMA(0,0,0)(1,0,0)₇ | 2.17 / 3.50 | 0.47 / 2.24 | **1.22** | −0.88 … 3.42 |
| 02 Alcohol & tobacco | 16 | 100 % | ARIMA(0,0,0) | – / 0.18 | – / 0.03 | **0.68** | 0.29 … 1.06 |
| 03 Clothing | 19 | 70 % | ARIMA(0,0,0) | 15.97 / 12.58 | 5.99 / 0.83 | **1.58** | −3.37 … 6.64 |
| 04 Housing | 48 | 58 % | ARIMA(1,0,0) | 2.94 / 2.84 | −0.30 / 1.39 | **0.37** | −1.87 … 2.67 |
| 05 Furnishings | 30 | 100 % | ARIMA(0,0,0) | 1.27 / 0.82 | 0.86 / 0.34 | **0.44** | −0.24 … 1.12 |
| 06 Health | 18 | 86 % | ARIMA(0,0,0) | – / 0.50 | – / 0.08 | **1.80** | 0.55 … 3.08 |
| 07 Transport | 19 | 79 % | ARIMA(0,0,1) | 1.11 / 2.02 | 1.38 / 0.75 | **0.67** | −0.24 … 1.51 |
| 08 Communication | 14 | 80 % | ARIMA(0,0,0) | −0.64 / 1.15 | −0.29 / −0.02 | **0.97** | −3.19 … 5.28 |
| 09 Recreation | 25 | 83 % | ARIMA(0,0,0) | 2.30 / 0.33 | 1.01 / 1.27 | **1.57** | 0.19 … 2.93 |
| 10 Education | 11 | 92 % | ARIMA(0,0,0) | – / 0.24 | – / 0.01 | **0.77** | −2.86 … 4.70 |
| 11 Restaurants & hotels | 24 | 49 % | ARIMA(0,0,1) | – / 0.47 | – / 0.43 | **1.76** | 0.25 … 3.25 |
| 12 Insurance & finance | 6 | 46 % | bootstrap | – / 0.59 | – / 0.66 | **0.12** | 0.03 … 0.43 |
| 13 Personal care & misc. | 31 | 75 % | ARIMA(0,0,0) | 1.85 / 0.32 | 2.31 / 1.86 | **5.19** | 1.14 … 9.31 |
| **Headline** (Oct, Nov: 8 divisions / TÜİK all) | | | | **3.21 / 2.58** | **1.23 / 1.11** | **1.22** | **0.40 … 2.02** |

Notes on the table:
- **"–":** the average method needs the whole previous month, and these divisions' usable data starts in mid-October or later.
- **Weight kept:** the share of the division's store weight that passes the roster, coverage and scraper-break rules.
- **Housing:** rent comes from asking prices on Hepsiemlak listings, which are biased low (see §5).

![December forecast by division](../reports/forecast_dec/division_forecast.png)

## 4. Does the forecasting work? Three checks

**(a) Rehearsal: train on October only, forecast November** (same code, 30-day horizon, average method):

| | Model | 95 % band | Drift | Naive (Nov = Oct) | **TÜİK Nov** |
|---|---|---|---|---|---|
| Headline | **1.61** | 0.83 … 2.39 | 1.67 | 2.71 | **1.11** |
| Food | **1.42** | −0.17 … 2.97 | 1.41 | 2.17 | **2.24** |

- **Headline.** TÜİK's 1.11 is **inside** the 95 % band, and the model is closer than both benchmarks. Most of the remaining gap comes from clothing. October's new-season jump (+16 %) is extrapolated into November (forecast +12.9 %, TÜİK 0.83). A model trained on a single month cannot know that the jump is seasonal. Clothing carries 7.9 % of the headline weight.
- **Food.** TÜİK is inside the band.

**(b) December so far** (observed from 1 Dec to the last scraped day, not used for fitting):
- **Headline.** For 1–11 Dec, the last day all divisions are scraped, the observed change is −0.27 %. The forecast was +0.33 %, with a 95 % band of −0.42 … 1.06, so the observation is inside the band. 11 of 13 divisions are inside their own 95 % band.
- **Misses:**
  - Communication: −6.0 % by 11 Dec, a large early-December fall that has not been examined store by store yet;
  - Alcohol & tobacco: +0.97 % by 16 Dec, against a band up to 0.72.
- **Food.** +1.11 % to 17 Dec, against a forecast of +0.87 %.

![Headline path](../reports/forecast_dec/headline_path.png)

**(c) The real test.** TÜİK publishes December 2026 on **5 January 2027**. `tuik_cpi_division_mom.csv` then gets the December rows, and the forecast can be scored.

## 5. Caveats

1. **Short sample.** Sixty-one days (42–49 for five divisions) cannot identify seasonality. December effects such as the Black Friday aftermath and year-end price lists are not in the model.
2. **Scraped level vs TÜİK.** Our matched-model Jevons index runs **below TÜİK for food** (Oct 2.17 vs 3.50, Nov 0.47 vs 2.24). Matched products miss price rises that come in through new items, so the food forecast is probably low.
3. **Rent is measured from asking prices.** A Hepsiemlak listing's asking price rarely changes while the flat is advertised; rent increases enter through new listings, which a matched-model index does not follow. TÜİK measures what sitting tenants pay. Scraped rent therefore runs **below** TÜİK (the median city reads −0.9 % in Oct and −0.3 % in Nov), and the housing forecast (+0.37 %) is probably low. Housing still matches TÜİK in October (2.94 vs 2.84); this is partly luck, because the other housing stores offset the low rent reading.
4. **Representativeness.** In insurance and restaurants, the daily roster covers less than half of the division's store weight. These forecasts are indicative only.
5. **Rehearsal look-ahead.** The rehearsal uses the same store selection as the main run, and that selection looks at November data to find scraper breaks. The model fit itself uses October only.

## 6. Files

| File | Content |
|---|---|
| `src/forecasting/forecast_dec.py` | the whole procedure |
| `src/forecasting/tuik_cpi_division_mom.csv` | now includes November 2026 (TÜİK bulletin of 3 Dec 2026) |
| `reports/forecast_dec/division_forecast.csv` | per-division table, including rehearsal and December check columns |
| `reports/forecast_dec/headline.csv`, `summary.json` | headline numbers; stores, weights, dropped stores and diagnostics per division |
| `reports/forecast_dec/*.png` | the two figures |
