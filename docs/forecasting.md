# 📈 Forecasting Daily Food Inflation with ARIMA, VARIMA and GARCH

> **Research Group:** Inflation Research Study (Özyeğin University)
> **Topic:** Statistical time-series forecasting of the scraped food (COICOP 01) price index
> **Data:** 24 supermarket chains, `InflationItems/Datas/01_Food/`, 2026-02-20 → 2026-11-05
> **Run:** 2026-11-06, on the re-coded datasets (all CSVs now carry `sub_category_number`; see §8 for changes since the first run)
> **Status:** Moved here from `InflationResearchStudy/Inflations/Experiments/forecasting/` on 2026-11-18. The numbers in this report are from the 2026-11-06 run. A re-run reproduces every bilateral link of that run exactly, but the files in `reports/forecasting/` are regenerated from whatever data upstream currently holds, so they can differ from the text below.
> **Reproduce:** `uv run python -m src.forecasting.run --rebuild` from the repo root (about 5 min; upstream data via `src/upstream.py`)

---

## 📌 Executive Summary

We built a **daily food price index** from 1,910 scraped store-day CSV files. It rose **+12.3 %** between 20 Feb and 5 Nov 2026 (branch-weighted; +16.7 % equal-weighted). We then fitted the three model families on its daily log-returns.

| Question | Answer |
|---|---|
| Best univariate model | **SARIMA(2,0,1)(1,0,0)₇ + constant** on daily returns (i.e. ARIMA(2,1,1) with drift plus a weekly AR term on the log index), chosen by BIC |
| What it really says | Daily food inflation is **a drift of 0.042 % per day (≈ 1.3 % per month) plus noise, with a mild day-of-week pattern** (weekly AR coefficient 0.19). |
| **7-day forecast** (to 12 Nov) | **+0.45 %** |
| **30-day forecast** (to 5 Dec) | **+1.47 %** (95 % band −0.21 … +3.14 %) |
| **Projected November m/m food inflation** | **+1.35 %** (95 % band −0.25 … +3.04 %) |
| VAR / VARMA (4 stores) cross-check, 30 days | +1.80 % (VAR(4)) / +1.50 % (VARMA(1,1)), consistent with ARIMA |
| Cross-store dynamics | **None robust.** BIC chooses 0 lags. No Granger-causality test survives a multiple-testing correction (smallest p = 0.046). |
| GARCH | **No volatility clustering.** ARCH-LM p = 0.66, and every fitted ARCH coefficient is exactly 0. |
| Backtest | At 30 days ARIMA has **36 % lower RMSE than a random walk**, but the **historical mean is as good or better at every horizon** (1.32 vs 1.35 pp at 30 days). |

**Bottom line:** with about 8.5 months of data, a 2.5-month scraping gap and few stores in some periods, the statistically honest forecast is **"recent drift ± uncertainty"**. ARIMA formalises it and adds a small weekly effect, but it does not beat the plain mean. VARIMA and GARCH add no predictive value on this sample. They serve as diagnostics showing that there are no lead–lag or volatility regimes to exploit.

---

## 1. Data

| Item | Value |
|---|---|
| Stores | 24 (A101, Migros, Macrocenter, CarrefourSA, Gurmar, Hapeloglu, Marketzade, Şok, Tarım Kredi, …) |
| Dated CSV files read | 1,910. Since 2026-11-06, all have the standard header `product_name, price, category_number, sub_category_number`. |
| Price comparisons computed | 1,857 (88 month-to-month anchor links, 1,769 within-month comparisons) |
| Median matched SKUs per comparison | 3,918 |
| SKUs with a TÜİK 5-digit subclass | **58 %** on average. The 2026-11-06 re-coding filled `sub_category_number` from each store's own labels, so this is up from 45 %. |
| Comparisons using the subclass-weighted formula | **84 %** (up from 60 %); the rest fall back to the unweighted Jevons |

**Coverage is very uneven.** This is the main constraint of the study:

| Period | Avg. stores per day | Used for |
|---|---|---|
| **Segment A**: 22 Feb – 2 Jun (101 days) | 11.0 | ARIMA, robustness for GARCH |
| 3 Jun – 11 Aug (71 days) | **1–2** (almost only Gurmar) | **masked** (set to missing) |
| **Segment B**: 12 Aug – 5 Nov (86 days) | 12.6 | ARIMA, GARCH, VAR/VARMA |

Days with fewer than 3 stores are set to **missing** rather than deleted. ARIMA's Kalman filter skips them naturally. The GARCH and VAR models need an unbroken series, so they use Segment B only.

---

## 2. Index Construction

`build_index.py` builds the index from the store-level CSVs. It reuses `turkey_inflation._parse_price / _norm` and `store_weighted_prototype` (`classify`, `jevons` logic, `market_weights`).

### 2.1 Bilateral store relative (two-stage Jevons)

For store $m$ between dates $0$ and $t$, products are matched on their normalised name. Then:

$$J_{m,c} = \exp\Big(\tfrac{1}{n_c}\sum_{i\in c}\log\tfrac{p_{i,t}}{p_{i,0}}\Big)\quad(n_c\ge 3),\qquad
R_m = \frac{\sum_c W_c\,J_{m,c}}{\sum_c W_c}$$

$W_c$ is the TÜİK 2026 weight of 5-digit subclass $c$. Each product's subclass comes from its `sub_category_number`, or from the name classifier when that is empty. If fewer than 40 % of the SKUs are classified, we use $R_m$ = Jevons over all matched SKUs instead.

### 2.2 Monthly anchoring (drift-free within the month)

Every store-day is compared **directly** with the store's first observation of the month (its *anchor*). The anchors are then chained month to month:

$$\log I_{m,t} = \log I_{m,a_k} + \log R_m(a_k, t),\qquad \log I_{m,a_k} = \log I_{m,a_{k-1}} + \log R_m(a_{k-1}, a_k)$$

This is the same idea as HICP's fixed within-year base. We first tried plain day-to-day chaining, and it **failed badly**:

| Store | Day-to-day chain, old ±80 % filter | Day-to-day chain, symmetric filter | Direct first-vs-last |
|---|---|---|---|
| Macrocenter | −39.4 % | +4.1 % | +2.7 % |
| Migros | −11.3 % | +9.3 % | +18.7 % |
| CarrefourSA | −6.8 % | +1.0 % | +17.5 % |
| HappyCenter | −31.5 % | −3.7 % | +6.0 % |

Two lessons came out of this:

1. **The old repo outlier rule `|p₁/p₀ − 1| ≤ 80 %` was asymmetric in logs.** It kept a −50 % promotion but dropped the +100 % rebound, so any chained index drifted down. We use $|\log r| \le \log 1.8$. *This was **fixed in `turkey_inflation.py` on 2026-11-06**, and `Final_Reports` were regenerated with it.*
2. Even with a symmetric filter, daily chaining of promotion-heavy chains drifts down (chain drift). Monthly anchoring removes most of it.

### 2.3 From stores to the daily aggregate

Each store's log-index is linearly interpolated over missing days (gaps ≤ 45 days) and differenced into daily log-returns $r_{m,t}$. The aggregate is:

$$r_t = \sum_m w_{m,t}\, r_{m,t},\qquad I_t = 100\cdot\exp\Big(\sum_{s\le t} r_s/100\Big)$$

$w_{m,t}$ are segment-preserving branch-count weights over the stores observed that day (`market_weights`). An equal-weight index is also produced.

**Sanity check against the repo's monthly numbers.** These are from `Final_Reports/turkey_inflation_summary.csv`, regenerated on 2026-11-06:

| Month | Our index, branch-wt | Our index, equal-wt | Repo Carli `avg_inflation_01` | Repo Dutot `basic_index_01` |
|---|---|---|---|---|
| Mar 2026 | 1.42 % | 1.59 % | 2.70 % | 1.44 % |
| Apr 2026 | 0.10 % | 1.41 % | 2.26 % | 2.53 % |
| May 2026 | 1.17 % | 1.98 % | 1.44 % | 0.87 % |
| Sep 2026 | 1.97 % | 1.15 % | – | – |
| Oct 2026 | 1.94 % | 1.92 % | – | – |

Our Jevons index sits below the repo's Carli mean, which is expected because Carli is biased upward. It is in the same range as the Dutot index. The branch-weighted April figure (0.10 %) is low because A101, which carries most of the weight, barely moved in April; the equal-weight index gives 1.41 %. Jun–Aug are left out because they rest on a single store.

---

## 3. Methodology

All models are fitted on daily % log-returns $r_t = 100\,\Delta\log I_t$ (`models.py`).

### 3.1 Stationarity

| Series | ADF p | KPSS p | Verdict |
|---|---|---|---|
| log index, Segment A | 0.37 | ≤ 0.01 | non-stationary |
| log index, Segment B | 0.81 | ≤ 0.01 | non-stationary |
| returns, Segment A | < 0.001 | ≥ 0.10 | stationary |
| returns, Segment B | < 0.001 | ≥ 0.10 | stationary |

The log index is I(1) and returns are I(0), so we model returns with $d = 0$, which is ARIMA$(p,1,q)$ on the log level. KPSS p-values are clipped at the table bounds.

### 3.2 ARIMA

$$\phi(L)\,\Phi(L^7)\,(r_t-\mu) = \theta(L)\,\varepsilon_t,\qquad \varepsilon_t\sim\text{WN}(0,\sigma^2)$$

The grid covered $p,q\in\{0..3\}$, $d\in\{0,1\}$ and a weekly seasonal AR term ($s=7$). The seasonal term was tested because the lag-7 ACF of Segment B (**0.35**) is well above the 95 % band (0.21).

- **AIC** picks ARMA(3,3). Its AR roots have modulus 1.10, 1.10, 1.98 and its MA roots 1.16, 1.08, 1.08, so they nearly cancel. That is over-fitting.
- **BIC** picks **SARIMA(2,0,1)(1,0,0)₇**, and we use it. The same model without the weekly term is only 0.14 BIC points worse, so the weekly effect is real but modest.

| Parameter | Estimate | s.e. | p |
|---|---|---|---|
| μ (drift, % per day) | **0.0420** | 0.0101 | < 0.001 |
| φ₁ | 0.834 | 0.111 | < 0.001 |
| φ₂ | −0.173 | 0.104 | 0.095 |
| θ₁ | −0.900 | 0.071 | < 0.001 |
| Φ₁ (weekly, lag 7) | **0.190** | 0.083 | 0.022 |
| σ² | 0.122 (σ = 0.35 % per day) | | |

φ₁ ≈ −θ₁ shows that the AR and MA parts largely offset each other. What remains is the drift plus a weekly echo: a price move on a given weekday is partly repeated a week later, which fits weekly promotion cycles. The residuals are white: Ljung–Box p = 0.46 / 0.12 / 0.18 at lags 7 / 14 / 21.

### 3.3 VARIMA (VAR / VARMA)

$$\mathbf r_t = \mathbf c + \sum_{i=1}^p A_i\,\mathbf r_{t-i} + \mathbf u_t + \sum_{j=1}^q M_j\,\mathbf u_{t-j}$$

$\mathbf r_t$ holds the daily returns of **A101, Migros, Macrocenter and Gurmar**. These four have complete data from 12 Aug to 4 Nov (85 observations), and each series is I(0), so VARIMA reduces to VARMA on returns.

- VAR lag selection: **AIC and FPE choose 4 lags, while BIC and HQIC choose 0.** We fit VAR(4) as the AIC choice, but with 64 lag coefficients on 85 observations it is heavily over-parameterised. BIC's answer, that there is no exploitable dynamics, is the safer reading.
- VARMAX comparison: VARMA(1,1) has the best AIC (197.0, vs 212.4 for VAR(1) and 210.3 for VMA(1)), while VMA(1) has the best BIC (283.6 vs 285.7 for VAR(1) and 309.3 for VARMA(1,1)).

### 3.4 GARCH

$$\varepsilon_t = \sigma_t z_t,\qquad \sigma_t^2 = \omega + \alpha\,\varepsilon_{t-1}^2 + \gamma\,\varepsilon_{t-1}^2\mathbb 1_{\varepsilon_{t-1}<0} + \beta\,\sigma_{t-1}^2$$

These are fitted on the ARIMA residuals, with three variants: GARCH(1,1) with normal errors, GARCH(1,1) with Student-t errors, and GJR-GARCH(1,1) with Student-t errors.

### 3.5 Backtest

We ran a rolling-origin evaluation. Training starts with the first 70 % of days (to about 20 Sep), the model is refitted every 2 days, and we score the cumulative 1-, 7- and 30-day change. Windows that contain masked days are not scored. Benchmarks:
- random walk on the level (forecast change = 0)
- historical mean return × h
- drift equal to the last 30 days' mean × h

Interval coverage is checked using 300 simulated ARIMA paths per origin, with and without GARCH rescaling.

---

## 4. Results

### 4.1 Index and forecast

![Index and forecast](../reports/forecasting/figures/index_forecast.png)

| Horizon | Date | Index | Cumulative change | 80 % band | 95 % band |
|---|---|---|---|---|---|
| last obs. | 5 Nov | 112.35 | – | – | – |
| 7 days | 12 Nov | 112.85 | +0.45 % | 111.94 – 113.70 | 111.48 – 114.17 |
| to 1 Dec | 1 Dec | 113.80 | +1.29 % | 112.63 – 115.01 | 112.01 – 115.70 |
| 30 days | 5 Dec | 114.00 | **+1.47 %** | 112.76 – 115.23 | 112.11 – 115.88 |

**November 2026 m/m food inflation** (1 Nov → 1 Dec; the first 5 days are observed and the rest forecast): **+1.35 %** (95 %: −0.25 … +3.04 %).

![Returns](../reports/forecasting/figures/returns.png)
![ACF/PACF](../reports/forecasting/figures/acf_pacf.png)

### 4.2 VARIMA: who leads whom?

![Impulse responses](../reports/forecasting/figures/var_irf.png)

Granger causality tests from the VAR(4), with 12 tests and a Bonferroni threshold of 0.004:

| Cause → Effect | F | p |
|---|---|---|
| Gurmar → A101 | 2.46 | 0.046 |
| Gurmar → Migros | 2.08 | 0.083 |
| A101 → Migros | 1.84 | 0.12 |
| all other pairs | ≤ 1.83 | ≥ 0.12 |

**No pair is significant after correction.** In the first run, Migros → A101 was significant (p = 0.0006). It disappeared once products were weighted by their real subcategory codes, which confirms it was an artefact and should not be interpreted. The impulse responses only wiggle around zero (±0.1 % per day) and show no systematic pass-through between stores.

The VAR(4) and VARMA(1,1) 30-day aggregate forecasts are **+1.80 %** and **+1.50 %**, close to the ARIMA's +1.47 %. Note that in this 4-store system A101 carries 87 % of the branch weight.

### 4.3 GARCH: is there a volatility regime?

![Conditional volatility](../reports/forecasting/figures/garch_volatility.png)

| Segment | Model | α | β | α+β | α p-value | BIC |
|---|---|---|---|---|---|---|
| B | **GARCH(1,1)-normal** (best BIC) | **0.000** | 0.990 | 0.99 | 1.00 | 403.5 |
| B | GARCH(1,1)-t | 0.000 | 0.934 | 0.93 | 1.00 | 405.5 |
| B | GJR-GARCH(1,1)-t | 0.000 | 0.922 | 0.93 | 1.00 | 409.9 |
| A | GARCH(1,1)-t | 0.070 | 0.930 | 1.00 | 1.00 | 587.0 |

- **ARCH-LM test (7 lags): p = 0.66 in Segment B and 0.72 in Segment A.** We find no conditional heteroskedasticity.
- In Segment B, **α is exactly 0 in every variant**. With α = 0, past shocks do not affect future variance, so the model collapses to constant volatility (σ ≈ 0.17–0.19 % per day). The Segment A fit is degenerate again (α+β = 1, α insignificant).
- So there is no volatility regime to model, and the GARCH plot is effectively flat.

### 4.4 Backtest

![Backtest RMSE](../reports/forecasting/figures/backtest_rmse.png)

RMSE of the cumulative change, in percentage points (lower is better):

| Model | 1-day | 7-day | 30-day |
|---|---|---|---|
| SARIMA(2,0,1)(1,0,0)₇, BIC | 0.274 | 0.576 | 1.350 |
| ARIMA(3,0,3), AIC | **0.266** | 0.607 | 1.397 |
| Historical mean | 0.273 | **0.487** | **1.315** |
| Drift (30-day mean) | 0.275 | 0.570 | 1.809 |
| Random walk (no change) | 0.280 | 0.618 | 2.117 |
| *n forecasts* | 39 | 36 | 25 |

95 % interval coverage (target 95 %):

| Model | 1-day | 7-day | 30-day |
|---|---|---|---|
| SARIMA (BIC) | 100 % | 100 % | **72 %** |
| SARIMA + GARCH | 94.9 % | 94.4 % | 48 % |

What the backtest shows:
- **Inflation is persistent, so a no-change forecast is the wrong benchmark.** At 30 days every model that carries a drift beats the random walk by 36–38 %.
- **The historical mean is the model to beat, and nothing beats it.** It is best at 7 and 30 days and within 0.01 pp of the best at 1 day. The 30-day windows overlap heavily, so the 25 forecasts amount to only about 2 independent observations.
- **The bands are now conservative at short horizons** (100 % coverage instead of 95 %) and closer to calibrated at 30 days (72 %, up from 32 %). The re-coded index is noisier (σ 0.35 vs 0.27 % per day), which widens the bands. The 30-day bands are still somewhat too narrow, because the drift sped up from about 1 %/month in spring to about 2 %/month in Sep–Oct.
- GARCH rescaling makes coverage worse at every horizon, which confirms the ARCH-LM verdict.

---

## 5. Comparison with the repo's monthly figures

See the table in §2.3. Our index is a geometric (Jevons), TÜİK-subclass-weighted, branch-weighted daily index. It runs below the repo's arithmetic Carli figures (Mar: 1.42 % vs 2.70 %) and close to the Dutot figures in March. The projected **+1.35 % for November** is a little below Sep–Oct (1.97 %, 1.94 %), because the drift is estimated on the whole sample, which includes the slower spring.

---

## 6. Limitations

1. **Short and broken sample:** 187 usable days and a 71-day hole in Jun–Aug. Monthly ARIMA (8 points) is impossible, and forecasts beyond about 30 days are not informative.
2. **Interpolation:** linear interpolation over scraping gaps produces runs of identical returns. That creates some artificial autocorrelation.
3. **Weighting concentration:** segment-preserving branch weights give the observed hard discounters **87 %** of the daily index. A101 alone has 87 % in April, 65 % in mid-October and 45 % on 4 Nov, because BİM is not scraped and Şok is sparse. The equal-weight index rose faster (+16.7 % vs +12.3 %).
4. **Matching on product names:** scraper format changes rename products and break matches for that comparison. Monthly anchoring limits the damage.
5. **Classification:** 42 % of SKUs still have no TÜİK subclass, and 16 % of comparisons fall back to the unweighted Jevons.

## 7. Next Steps

- ✅ Asymmetric outlier rule fixed in `turkey_inflation.py`, and `Final_Reports/` regenerated (2026-11-06).
- ✅ `sub_category_number` added to all non-compliant datasets (2026-11-06).
- Once data reaches about 18–24 months: monthly SARIMA, and **ARIMAX with exogenous drivers** (USD/TRY, Brent, minimum-wage dummies, TÜİK releases).
- VARMA on **COICOP subgroups** (`reports/forecasting/food_returns_by_subgroup.csv` is already produced), e.g. bread, meat, vegetables, to study sectoral pass-through.
- Model the **weekly cycle** explicitly (day-of-week dummies or a weekly-frequency model) now that the re-coded index shows a lag-7 effect.
- Rebuild the index with **regular (non-promotional) prices** where scrapers provide them (Macrocenter `RegularPrice`, A101 `normal_fiyat`, Hapeloglu `regular_price`).

---

## 8. What changed since the first run (2026-11-05 data, before re-coding)

The input prices are identical. The only difference is that 6,061 CSVs now carry `sub_category_number`, so far more products are weighted by their real TÜİK subclass.

| | First run | This run |
|---|---|---|
| SKUs with subclass / subclass-weighted comparisons | 45 % / 60 % | **58 % / 84 %** |
| Index, 20 Feb → 5 Nov (branch / equal) | +11.2 % / +15.4 % | **+12.3 % / +16.7 %** |
| Daily noise σ | 0.27 % | 0.35 % |
| Chosen model | ARMA(2,1) | **SARIMA(2,0,1)(1,0,0)₇**: a weekly effect appears (lag-7 ACF 0.24 → 0.35) |
| 30-day forecast | +1.43 % (+0.24 … +2.66) | **+1.47 % (−0.21 … +3.14)** |
| November m/m | +1.09 % (−0.07 … +2.25) | **+1.35 % (−0.25 … +3.04)** |
| Migros → A101 Granger | p = 0.0006, significant | p = 0.26, **gone** |
| GARCH α (Segment B) | 0.53, insignificant | **0.00** |
| 30-day RMSE: SARIMA vs mean | 1.05 vs 1.08 (ARIMA slightly ahead) | 1.35 vs 1.32 (**mean slightly ahead**) |
| 30-day 95 % coverage | 32 % | 72 % |

The main conclusions are unchanged and now firmer: the forecast is the drift, cross-store and volatility dynamics are absent, and the historical mean is the benchmark to beat.

---

## Appendix: Files

| File | Contents |
|---|---|
| `src/forecasting/build_index.py` | loads CSVs, builds the store and aggregate daily index |
| `src/forecasting/models.py` | stationarity tests, ARIMA grid, GARCH, VAR/VARMA and backtest helpers |
| `src/forecasting/run.py` | runs everything and writes `reports/forecasting/` |
| `reports/forecasting/food_index_daily.csv` | daily index (branch- and equal-weighted), returns, n_stores |
| `reports/forecasting/food_index_by_store.csv`, `reports/forecasting/food_returns_by_store.csv` | per-store series |
| `reports/forecasting/food_returns_by_subgroup.csv` | 4-digit COICOP group returns |
| `reports/forecasting/links.csv` | every bilateral comparison (n matched, method, % change) |
| `reports/forecasting/forecasts.csv`, `reports/forecasting/forecasts_var.csv` | ARIMA (+GARCH bands) and VAR/VARMA forecasts |
| `reports/forecasting/arima_grid.csv`, `arima_coefficients.csv`, `arima_ljungbox.csv` | ARIMA selection and diagnostics |
| `reports/forecasting/garch_models.csv`, `garch_volatility.csv` | GARCH fits and conditional σ |
| `reports/forecasting/var_granger.csv`, `var_coefficients.csv`, `var_model_comparison.csv` | VAR/VARMA results |
| `reports/forecasting/backtest_metrics.csv`, `backtest_coverage.csv` | backtest |
| `reports/forecasting/monthly_comparison.csv`, `summary.json` | monthly table and headline numbers |
| `src/store_weighted/` | store-weighted two-stage Jevons (`classify`, `market_weights`, weights CSVs) used by the index; see `docs/store_weighted/` |

CSV and pickle outputs are git-ignored; `figures/` and `summary.json` are tracked.
