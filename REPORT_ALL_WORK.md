# Measuring and Forecasting Inflation with Web-Scraped Prices: All Work to Date

*Report date: 11 December 2026. Project: Inflation Research Study (Özyeğin University), `InflationForecasting` repository.
Raw data: local copy of the `urazkagangunes/InflationResearchStudy` repository (`InflationItems/Datas`).*

This document brings together all the work done in the project so far. Merged sources:

| Source | By | Content | In this document |
|---|---|---|---|
| `RAPOR_imputasyon_ve_tahmin.md` | Arhan | Imputation, January-gap backtest, product-level baseline for Category 1, subclass inflation vs TÜİK, literature | Sections 1, 2.1–2.4, 4, 5, 10, Appendices A–B |
| `analysis.md` (= `docs/analysis.md`) | Kadir | On which days prices change (target days) | Section 3 |
| `docs/forecasting.md` | Onur | Daily food index; ARIMA, VARIMA, GARCH | Section 6 |
| `docs/imputation.md` + work of 20 November | Onur | Imputation of the June–July scraping gap and of all 13 groups from 1 March | Section 2.5, Appendix C |
| `docs/store_weighted/summary.md`, `reports/paper_windows_tables.html` | Onur | Store-weighted index and comparison with the ASYU 2026 paper windows | Section 7 |
| `DISSAL_PRIOR_DENEY_RAPORU.md` | Doruk | Transferring 2015–2025 TÜİK seasonality to the short web series; December 2026 – January 2027 forecasts | Section 8 |
| `rapor_auto_arima.md` | Kenan | Daily basket index (13 groups): AutoARIMA, drift, bottom-up vs persistence | Section 9 |

---

## List of studies

| # | Study | By | When / data | Section |
|---|---|---|---|---|
| 1 | Survey of the raw data, identification of data problems | Arhan | Feb – Nov 2026 data | 1 |
| 2 | Full-panel imputation (Wayback + per-product regression), first-of-month panel | Arhan | 1 Jan – 15 Nov 2026 | 2.1–2.2 |
| 3 | January-gap backtest (Wayback or regression?) | Arhan | 12 retailers, 48-day artificial gap | 2.3 |
| 4 | Price-change days (target days) analysis | Kadir | 16 retailers, data up to 6 Oct 2026 | 3 |
| 5 | Store-weighted index prototype, ASYU paper windows (March/April/May) | Onur | Mar – May 2026 | 7.1 |
| 6 | Daily food index; ARIMA, VARIMA, GARCH | Onur | 20 Feb – 5 Nov 2026, run of 6 Nov | 6 |
| 7 | June–July gap and imputation of all 13 groups from 1 March (20 draws), paper windows | Onur | 20–23 Nov 2026 | 2.5, 7.2, App. C |
| 8 | Product-level forecasting baseline for Category 1 (ARIMA, SARIMA, AutoARIMA, VARIMA, GARCH) | Arhan | 1 Feb – 15 Nov 2026 | 2.4, 4 |
| 9 | Subclass (5-digit) monthly inflation: web vs TÜİK | Arhan | Mar – Nov 2026, TÜİK data retrieved 3 Dec | 5 |
| 10 | Transfer of external seasonality / holiday-campaign priors | Doruk | Web panel 1 Mar – 26 Nov 2026 + TÜİK 2015–2025 | 8 |
| 11 | Daily basket index: AutoARIMA vs persistence, bottom-up | Kenan | 20 Feb – 19 Nov 2026, test 21 Oct – 19 Nov | 9 |
| 12 | Literature review | Arhan | – | 10 |

---

## 0. Executive summary

1. **The raw data has large gaps.** Weighted by the CPI basket, 95–97% of January–February, 96% of June–July and 66% of
   October need imputation. Most retailers were simply not scraped in these months (Sections 1, 2.1).
2. **The Wayback Machine did not help with imputation.** Matched prices cover about 0.01% of the panel; in the
   January-gap backtest they improve the index error by less than 0.1 pp (Sections 2.1, 2.3).
3. **For the January gap, the best method moves prices with the TÜİK food CPI:** 48-day index error 1.58 pp, versus
   2.62 pp for a trend + exchange-rate model (Section 2.3).
4. **The June–July gap was filled by multiple imputation constrained by TÜİK** (20 draws, all 13 groups, from 1 March).
   Each store ends the gap at its own measured price level. For food, the observed July figure of +4.74% (Gürmar only)
   falls to +0.40% after imputation (TÜİK 1.61%) (Section 2.5).
5. **There is no shared price-change calendar.** Weekly-flyer chains change prices on fixed weekdays (A101 Saturday,
   Migros Thursday), start-of-month chains on the 1st. Sunday should never be a target day (Section 3).
6. **The daily food index** rose 12.3% between 20 February and 5 November. The best model is SARIMA(2,0,1)(1,0,0)₇:
   a drift of 0.042% per day (about 1.3% per month) plus a mild weekly effect. Forecast November food inflation: +1.35%.
   There are no lead–lag effects between stores (VAR) and no volatility clustering (GARCH). **The historical mean was
   not beaten at any horizon** (Section 6).
7. **In product-level one-day-ahead forecasting, no model beat persistence (repeating the last price).** Filling
   missing values with linear regression is worse than leaving them as NaN for every model; filtering products by
   missing share does not change the result (Section 4).
8. **Subclass monthly inflation computed from web prices with the TÜİK method is on average about 4 pp away from TÜİK**
   (median about 1.9). Forward fill lowers the gap to 3.88; the "inflation = 0" benchmark is 4.21. Most of the gap comes
   from fresh fruit and vegetables (Section 5).
9. **In the ASYU paper's windows our index is below the paper** (March 1.30 vs 2.00). About 0.9 pp of the difference
   comes from using the Jevons (geometric) instead of the Carli (arithmetic) mean (Section 7).
10. **Transferring 2015–2025 TÜİK seasonality to the short web series lowered daily RMSE by 4.7–9.4% in all 5 model
    families.** Models with the prior forecast 1.11–1.17% official CPI for December 2026 and 2.87–3.06% for January 2027
    (Section 8).
11. **For the daily basket index covering all 13 groups, persistence is also not beaten significantly one day ahead.**
    Seven days ahead, drift and AutoARIMA cut the error by 20–30%, but not significantly (DM p ≈ 0.12–0.23). Forecasting
    the groups separately and combining them with TÜİK weights (bottom-up) gives the lowest error (RMSE 3.56 vs 3.70,
    p = 0.17) (Section 9).
12. **Literature:** simple persistence-type benchmarks are hard to beat. Successful studies with online prices forecast
    monthly inflation, not product prices, and use the online index as extra information (Section 10).

---

*Sections 1 and 2.1–2.4: by Arhan*

## 1. Data

### 1.1 Source

- Daily supermarket prices, 13 COICOP categories, approximately 420 supermarket/source folders.
- Most files contain only `product_name, price`; there is no product ID, category or URL. Products are matched by
  normalised name (lower-cased, whitespace corrected).
- Subcategory code: the `sub_category_number` column (7-digit COICOP 2018 item code). The team corrected these codes on
  3 December 2026; the corrected version was used.

### 1.2 Known data issues

| Issue | Effect |
|---|---|
| Pagination bug in the Gürmar scraper between 6 May and 17 August: ~5,100 rows per day but only 275 distinct products, each repeated ~19 times | This period is unreliable for Gürmar; `product-id` exists only from 7 May onwards |
| Most supermarkets stop in early June; they are scraped again between 11 Aug – 7 Sep and 23 Sep – 6 Oct | June–July is almost entirely empty |
| Gürmar `_1kg` rows (per-kg price, separate row) | Dropped |
| Files without date information in the file name (e.g. `onur_01.09.2026.csv` in a non-standard format, `cagri_all_products.csv`) | 189 files skipped in the food folder, 829 files across the whole panel |
| `kalemarketleri_prices_2026-08-25.csv` is in the Marketzade folder but is Kale's file | Reassigned to Kale |
| Some products have no subcategory code or have `0` | Products without a code are excluded; in food, `0` → `01199` (other food products) |

### 1.3 Category 1 (01_Food) scraped panel

`src/forecasting/load_food.py` → `data/processed/food_scraped.parquet`

- 1 February – 15 November 2026, mean price per product-day, no imputation.
- 10,747,107 product-day rows, 189,128 products; of these, 105,234 have a food subcategory code.
- Products eligible for forecasting (food code present, first observation ≤ 31 August): **82,714**.

---

## 2. Imputation work

### 2.1 Full panel imputation (1 January – 15 November 2026, all categories)

Code: `src/imputation/` · Summary: `reports/imputation/IMPUTATION_SUMMARY.md`

**Goal:** A complete price panel for every product on every day, so that all groups can work with the same data.

**Method (two steps):**
1. **Wayback Machine:** Archived product pages were retrieved for days with no scraped data. The price was extracted
   from JSON-LD or the meta price tag. A price was counted as an observation only if the product name matched a
   product in the panel exactly (precision first).
2. **Per-product linear regression:** price ~ date, fitted on the product's observed days (scrape + Wayback).
   - Gaps between observations were filled by interpolation, and days before the first and after the last
     observation by extrapolation.
   - Predictions were clipped to the range [0.5 × lowest observation, 2 × highest observation].
   - Products with a single observation were filled with a constant value.

Each row carries a flag: 0 scrape, 1 interpolation, 2 backward extrapolation, 3 forward extrapolation, 4 Wayback.

**Coverage:**
- 1,341,429 products, ~48.3 million product-days, 422 source folders.
- 1,074 files excluded: 829 undated file names, 183 empty or unreadable, 62 without a name/price column.
- **Wayback:** 207 supermarket sites were tried; 70 of them have archived pages containing prices. ~11.9 thousand
  archived pages were retrieved, and 3,789 product-days matched exactly. This is ~0.01% of the panel; it does not
  change the result.

**Why Wayback did not pay off:**
- **Coverage is very low.** The archive mostly holds supermarkets' home pages and category pages; very few individual
  product pages have been archived. Products that do have records generally have only one record across the whole
  gap. A single price gives the product's level on that day but not its price path.
- **Very slow.** The Wayback Machine frequently delays and limits requests (rate limit); retrieving thousands of
  archived pages took a very long time. The amount of data gained was not worth this cost.
- **Matching is difficult.** No match was made unless the product name on the archived page was exactly the same as
  the scraped name (precision first). This reduced the number of matched records even further.
- I therefore did not continue collecting Wayback data. The backtest in Section 2.3 reaches the same conclusion.

**Imputed share (weighted by CPI 2026 basket weight, supermarkets equally weighted within subcategory):**

| Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov (1–15) |
|---|---|---|---|---|---|---|---|---|---|---|
| 97% | 95% | 81% | 83% | 84% | 96% | 96% | 88% | 91% | 66% | 32% |

**Imputation share by category (product-days, unweighted):**

| Category | Imputed % | Category | Imputed % |
|---|---|---|---|
| 01 Food | 82.2 | 08 Communication | 85.6 |
| 02 Alcohol-Tobacco | 92.4 | 09 Recreation-Culture | 94.5 |
| 03 Clothing | 91.3 | 10 Education | 94.2 |
| 04 Housing | 94.0 | 11 Restaurants-Hotels | 99.6 |
| 05 Household goods | 83.0 | 12 Insurance | 94.7 |
| 06 Health | 92.0 | 13 Personal care | 84.3 |
| 07 Transport | 97.4 | | |

**Caveats:**
- Almost all of January–February is backward extrapolation from later data.
- The rows from Gürmar's May–August pagination bug remain in this panel as "observations".
- ~23% of product-days have no usable subcategory code (mostly `0` in clothing and household goods).
- Price change days within long gaps cannot be recovered by regression.
- A Wayback accuracy test (`wayback_validate.py`: comparison on products that have both a scraped and an archived price
  on the same day) was written, but its results are not in the repo.

### 2.2 First-of-month panel

Code: `src/imputation/first_of_month.py` · Outputs: `reports/imputation/first_of_month_*`

A single price for each product on the 1st of each month. Order of priority:
1. The price observed on that day (scrape or Wayback).
2. Otherwise, the observation from the previous day (last day of the previous month) or from the 2nd of the month; if
   both exist, the previous day.
3. Otherwise, the per-product linear regression value.

Basket-weighted shares (supermarkets equally weighted):

| Month | Observed % | Neighbouring day % | Regression % |
|---|---|---|---|
| Jan | 2.7 | 0.0 | 97.3 |
| Feb | 2.7 | 0.0 | 97.3 |
| Mar | 16.0 | 3.3 | 80.7 |
| Apr | 17.9 | 3.5 | 78.6 |
| May | 17.5 | 2.3 | 80.2 |
| Jun | 8.0 | 1.7 | 90.3 |
| Jul | 3.7 | 0.0 | 96.3 |
| Aug | 3.8 | 0.0 | 96.2 |
| Sep | 16.8 | 2.0 | 81.2 |
| Oct | 20.1 | 2.1 | 77.8 |
| Nov | 68.2 | 3.4 | 28.3 |

The neighbouring-day rule raises the share by at most ~3.5 pp. In the first-of-month panel, too, most of the weight is
regression.

### 2.3 The January gap: Wayback or regression? (backtest)

Code: `src/backfill_test/` · Details: `docs/backfill_test.md` (commit `f1fa523`)

**Question:** Depending on the supermarket, the scrapers started between 17 February and 13 March. Should the gap from
1 January to the start be filled by regression alone, or by Wayback + regression?

**Method:** The gap was recreated where the true prices are known.
- The first 48 days of prices for each supermarket were hidden; this is the same length as the real gap.
- The hidden days were filled using only information that would also be available in the real gap: prices after the
  window, daily USD/TRY, TÜİK monthly CPI, and Wayback records within the window.
- 12 supermarkets, 75,291 products.

| Method | Description |
|---|---|
| A0 backward carry | The first price after the window is repeated backwards (baseline) |
| A1 trend + exchange rate | Δlog price = α·day + γ·Δlog USD/TRY, fitted per supermarket |
| A2 food CPI | Prices move one-for-one with TÜİK food CPI (no fit) |
| A3 trend + food CPI | Δlog price = α·day + β·Δlog food CPI, fitted per supermarket |
| B Wayback | True price on captured days, log-linear in between, A2 before (assumes perfect matching) |
| Bg Wayback, real density | Like B, but with the Wayback coverage density of the real gap |

| Measure | A0 | A1 | **A2** | A3 | B | Bg |
|---|---|---|---|---|---|---|
| 48-day supermarket inflation error (absolute, pp) | 4.06 | 2.62 | **1.58** | 3.36 | 1.49 | 1.56 |
| Price error (MAPE, %) | 4.19 | 4.99 | 5.46 | 5.14 | 5.27 | 5.29 |
| Detecting price change days (F1) | 0.00 | 0.03 | 0.08 | 0.06 | 0.08 | 0.08 |

**Wayback coverage in the real gap:** 11.8% of products (15,060 of 127,387 products) have at least one record, but
only 0.2% of product-days. There is on average ~1 record per recorded product.

**Takeaways:**
- What makes the regression useful is food CPI. Trend + exchange rate (A1) misses the jump at the start of the year;
  food CPI rose 6.6% in January and 6.9% in February.
- Fitting the CPI coefficient per supermarket (A3) is worse than not fitting it (A2). In April–October the monthly
  CPI change does not vary enough to pin down the coefficient, and some coefficients came out negative.
- Even with perfect matching, Wayback adds only 0.02–0.09 pp on top of A2.
- No method can recover price change days (F1 ≤ 0.08).
- Backward carry (A0) gives the lowest per-product error, but because it shows zero inflation its index error is the
  worst. For an index, the right measure is the inflation error.
- Supermarkets do not track food CPI one-for-one: Gürmar (7.4%) and Migros (5.6%) rose faster, while A101, Hapeloğlu
  and Kale (2.3–2.5%) rose more slowly. For a single supermarket, A2's error can reach 3.8 pp.

**Recommendation:** For the January gap, regression on food CPI (A2). Wayback is not worth collecting for imputation.
The full panel in 2.1 does not yet apply this recommendation; it still uses per-product linear regression.

### 2.4 Missing value strategies in the forecasting models (Category 1)

Details: Section 4. Only the imputation-related results are given here.

| Strategy | How | Result |
|---|---|---|
| **Leave as NaN** | Missing days stay empty; state-space models (ARIMA/SARIMA) skip these days themselves | Best |
| **Linear regression fill** | Per-product price ~ day OLS line, fitted only on that window's training days, extended into the test window, clipped to [0.5·min, 2·max]; real days are unchanged | Clearly worse in every model |
| **Forward fill** | Missing day = last real price (forward only, never backward) | Not tried with the models; tried only in the TÜİK-method index without model training (Section 5) |
| Backward fill | Not yet tried | Carries future information backwards, so risks leakage across the train/test split |

Why the linear fill performs poorly: the number of filled days is large, and when the line is extended beyond the
training window it adds a fabricated trend that quickly drifts away from the true price. The model fits these values
instead of the true price.

### 2.5 The June–July gap and imputation of all 13 groups from 1 March (daily indices)

*By Onur*

Code: `src/forecasting/build_index.py`, `src/forecasting/impute.py`, `src/forecasting/paper_windows.py` · Details:
`docs/imputation.md` · Outputs: `reports/index/<group>/`, `reports/paper_windows_tables.html`

Sections 2.1–2.4 deal with the product-level panel. This section fills the gaps in the **daily indices** of Section 6
(one index per COICOP main group).

**Problem.** Between 3 June and 11 August 2026 (71 days) most scrapers were not running. In food, 11 chains were scraped
in May, 4 in June, **1 in July** (Gürmar) and 13 in August. Until now these days were simply left missing. This has three
costs:

- Models that need an unbroken series (GARCH, VAR) can only use the 86 days after the gap.
- Backtests skip every window that touches the gap.
- The June and July monthly inflation figures come from a single store.

**How each group is affected (original plan):**

| Group | Categories | Situation | Treatment in the original plan |
|---|---|---|---|
| A: real gap | 01 Food (stores May–Aug 11/4/1/13), 03 Clothing (10/4/1/8), 08 Communication (7/3/1/4) | many stores before and after, almost none during | full imputation |
| B: sparse gap | 06 Health (no data Jun–Sep), 11 Restaurants (1/1/0/1) | no store linked on both sides of the gap | from official data only, flagged *low confidence* |
| C: no gap | 04 Housing (14/14/13/15), 05 Furnishings, 13 Personal care | scraped through the summer | only short gaps within individual stores |
| D: started later | 02 Alcohol & tobacco, 07 Transport, 09 Recreation, 10 Education, 12 Insurance | data begins in August–October | no backcasting in the original plan |

**Change of plan (20 November).** To align the indices with the ASYU 2026 paper's windows (Section 7), all groups were
filled **from 1 March 2026**. Group D was also backcast, but every such row carries a `backcast` flag. Values for these
months come largely from TÜİK and should not be read as independent measurements.

**Why not Wayback:** retailers' sites load prices with JavaScript from internal APIs, so archived copies usually lack
prices, and snapshots are rare and fall on random dates. The index needs at least 30 matched products per comparison,
which archives cannot provide daily for 20+ chains (the same conclusion as Sections 2.1 and 2.3).

**Method.** Each store's last prices before the gap are linked directly to its first prices after it (same products,
matched by name). This measures how much the store's prices changed across the gap; only the day-by-day path in between
has to be filled. For each gap day *t* the daily log price change is

  **r_t = f_t + c + u_t**

| Term | Meaning | Source |
|---|---|---|
| f_t | official monthly inflation of the group, spread evenly over the days of the month | TÜİK bulletins (table below) |
| u_t | a realistic daily price change: a randomly drawn real daily change of **the same store on the same weekday**, minus the store's mean change | the store's own observed data |
| c | a constant that makes the total over the gap equal the store's measured June→August change **exactly** | our index |

- **The level is right:** each store ends the gap at its real August price level.
- **The shape follows official data:** for clothing, TÜİK shows −0.18% in June and −3.93% in July (summer sales), so the
  filled path falls more in July.
- **The noise is realistic:** chains change prices on fixed weekdays (Section 3). Resampling each store's own same-weekday
  changes keeps that pattern and the real size of price jumps.
- **A straight line would mislead the models:** joining the two ends with a line removes daily volatility (biasing GARCH)
  and creates false autocorrelation (biasing ARIMA order selection).

**Uncertainty (multiple imputation).** We generate **20 independent draws** of the filled data. Each forecasting model is
to be fitted on every draw and the results combined with Rubin's rules (point estimate = mean over draws; variance =
within-draw + between-draw). Stores are combined with branch-count weights as on observed days; days with no linked store
are filled at group level from f_t plus noise and flagged low-confidence.

**Rules that keep it honest:** filled days are used for model fitting only, **never for scoring forecasts**. The
original series with gaps masked remains the default. With imputation switched off, the new code reproduces the old food
index exactly (maximum difference 0.0 on every output) ✅.

**Official benchmark (TÜİK CPI, month-on-month %, 2025 = 100, COICOP 2018):**

| Group | Jun | Jul | Aug | Sep | Oct |
|---|---:|---:|---:|---:|---:|
| 01 Food & non-alcoholic beverages | 0.17 | 1.61 | 0.22 | −0.20 | 3.50 |
| 02 Alcoholic beverages & tobacco | 3.46 | 1.93 | 6.89 | 0.88 | 0.18 |
| 03 Clothing & footwear | −0.18 | −3.93 | −3.54 | 3.98 | 12.58 |
| 04 Housing | 2.30 | 2.25 | 2.26 | 2.71 | 2.84 |
| 05 Furnishings | 1.98 | 1.70 | 1.75 | 1.83 | 0.82 |
| 06 Health | 1.17 | 10.74 | 0.70 | 0.35 | 0.50 |
| 07 Transport | −0.05 | 2.59 | 4.82 | 2.79 | 2.02 |
| 08 Information & communication | 1.87 | 2.04 | 2.60 | 2.16 | 1.15 |
| 09 Recreation & culture | 1.00 | 1.24 | 1.87 | 0.72 | 0.33 |
| 10 Education | 1.72 | 1.32 | 8.62 | 14.19 | 0.24 |
| 11 Restaurants & accommodation | 2.11 | 2.28 | 1.50 | 1.41 | 0.47 |
| 12 Insurance & financial services | 1.06 | 1.01 | 0.05 | 3.40 | 0.59 |
| 13 Personal care & misc. | 1.04 | 1.11 | 2.39 | 1.08 | 0.32 |
| **Headline CPI** | **0.99** | **1.78** | **1.84** | **1.84** | **2.58** |

`src/forecasting/tuik_cpi_division_mom.csv` now covers March–October for all 13 groups. March and May were confirmed by two
sources; in April the groups other than 00/01/04/07 come from one source (webtufe.com's TÜİK column). Weighted by TÜİK's
2026 basket weights, the 13 groups reproduce headline CPI within 0.15 pp every month.

**First food result and the bridge link.** The first run cut the number of days with fewer than 3 stores **from 72 to 2**,
but only 3 of the 13 food stores were linked across the gap (Gürmar, Hapeloğlu, Marketzade). The index chains each store
through its first scrape day of each month; for A101, Migros, Arden and Kale the May and August anchors are more than 100
days apart, so the link was not attempted (the published index has the same break). **Fix:** when the anchor link fails, a
**bridge link** is built from the last linked date before the gap to the next anchor (about 72 days). A101, Arden, Kale,
Macrocenter and Migros are now linked across June–July. The imputed food change over June+July is about −0.5%; the old
masked index showed +3.8%, driven by Gürmar.

**Food (01), March – October, monthly % (1st of the month to 1st of the next):**

| Month | Observed (gaps unfilled) | Imputed (mean of 20 draws) | 90% band | TÜİK |
|---|---:|---:|---|---:|
| Mar | 1.42 | 1.30 | 0.18 … 2.37 | 1.80 |
| Apr | 0.10 | 0.14 | 0.01 … 0.27 | 3.70 |
| May | 1.17 | 1.24 | −0.13 … 2.27 | −0.48 |
| Jun | −0.92 | −0.78 | −2.48 … 0.53 | 0.17 |
| Jul | 4.74 | 0.40 | −1.42 … 2.26 | 1.61 |
| Aug | 0.51 | 0.60 | −0.46 … 1.88 | 0.22 |
| Sep | 1.97 | 1.98 | 1.89 … 2.08 | −0.20 |
| Oct | 1.94 | 1.92 | 1.85 … 1.98 | 3.50 |

The band measures only the uncertainty from the filled days (months with no filled days have a zero-width band). Each
store's total change across the gap is fixed, the shape within a month follows TÜİK, and sampling error of observed prices
is not included.

**The clothing problem and its fix.** The observed clothing (03) index fell about **−40%** from March to November while
TÜİK rose about **+28%**. The cause is markdown bias in matched-model indices: the same item is discounted over the season
and then delisted, while new-season items never match. Fix (`build_index.relative_unmatched`, clothing only): compare the
geometric mean of **all** listed prices in each 7-digit item cell. March→November is now about +19…23%; the monthly timing
is still noisy (Colins, Mudo).

**Status.** All 13 groups are built and imputed. The store roster comes from the upstream daily audit (stores with SUCCESS in
the last 14 days); roster stores are backcast to 1 March and filled forward to the last day (`backcast` flag). The only audit
source not matched is 12 MoneyTransferFees/DenizBank. Monthly results for all 13 groups are in Section 7.2 and Appendix C.
Not yet done: re-estimating the forecasting models on the 20 draws (`run.py --impute mi`) and the hold-out validation
(delete September–October, impute it, compare with the truth).

---

## 3. On which days do prices change? (target days analysis)

*By Kadir*

Code: `src/target_days/` · Details: `docs/analysis.md` · 16 supermarkets, data up to 6 October 2026.

**Definitions:**
- *Regular price:* the shelf price with discounts filtered out; a drop of more than 0.5% is treated as a discount for
  up to 35 days.
- *Change:* the regular price moving by more than 0.5% relative to the previous day (both days must be observed).
- *Target days:* the days on which a forecasting model is to be run; any rule that maps a date to yes/no.

**Findings:**
1. **There is no common calendar.** The rule from the Gürmar pilot (the 1st, 14th, 15th and 16th of the month +
   holidays) selects 19% of days and captures 20% of changes in other chains; it is no better than random selection.
2. **The type of chain is decisive.** Weekly-flyer chains change prices on fixed weekdays (A101 Saturday, Migros
   Thursday); start-of-month chains change on the 1st of the month (Gürmar, Kim, Cagri).
3. **Day-of-month peaks do not carry over to the next month** (lift 0.99). Weekday rules do carry over.
4. **Sunday should never be a target day:** 14% of days, 6.6% of changes.
5. **Persistence test** (rule selected on February–June and frozen, scored on August–October):

| Chain | Rule | Days per month | Test coverage |
|---|---|---|---|
| A101 | Saturday (+ Wednesday) | 4.3 (8.7) | 56% (96%) |
| Migros | Thursday (+ Wednesday, Friday) | 4.3 (13) | 62% (81%) |
| Gürmar | 1, 3, 16 (and 7, 8, 31) | 5–6 | 54% (borderline) |
| Kim | Days of month including the 1st + its own change on the previous day | ~10 | 58% (weak) |
| Macrocenter | Thursday + Friday | 8.7 | 56% (weak) |
| Hapeloğlu | none | – | ~45% of days needed for 50% |

**Method comparison** (the 1st of each month as the starting point, rule selected from the past only):

| Method | Days selected | Changes captured |
|---|---|---|
| Best rule per chain | 18.5% | **28.4%** |
| Best 2 weekdays in training | 28.6% | 37.8% |
| Gürmar pilot rule | 18.9% | 19.8% |
| Learned day selector (LightGBM) | 16.5% | 12.3% |

The learned selector loses to simple calendar rules: ~900 chain-days are too few to learn from.

**Change rates by chain** (daily change rate %, `docs/analysis.md`):

| Chain | Days | Mean rate % | 1st % | Busiest days of month (rate %) | Weekday |
|---|---|---|---|---|---|
| A101 | 95 | 0.67 | 0.9 | 9: 2.1 · 23: 1.8 · 18: 1.4 | Sat 2.4 · Wed 1.6, others ≤ 0.4 |
| Arden | 88 | 0.58 | 0.6 | 5: 3.4 · 6: 2.7 · 9: 2.4 | Tue 1.3 |
| Basdas | 84 | 1.29 | 0.8 | 2: 5.8 · 25: 3.1 · 17: 3.1 | Wed 2.1 · Mon 2.0 · Sun 0.0 |
| CarrefourSA | 74 | 1.56 | 3.3 | 26: 6.3 · 21: 5.9 · 9: 3.8 | Thu 2.7 |
| Cagri | 34 | 1.91 | 7.0 | 1: 7.0 · 17: 5.7 · 20: 4.8 | Fri 3.5 · Sun 0.0 |
| Gürmar | 112 | 0.95 | 8.6 | 1: 8.6 · 16: 2.6 · 15: 1.5 | Tue 1.9 |
| Hapeloğlu | 131 | 0.83 | 0.7 | 3: 2.0 · 15: 1.4 · 24: 1.4 | flat |
| Kale | 105 | 0.86 | 1.2 | 5: 2.0 · 6: 1.7 · 3: 1.7 | Fri 1.6 |
| Kim | 114 | 1.50 | 8.5 | 1: 8.5 · 20: 2.8 · 18: 2.6 | Thu 2.2 |
| Macrocenter | 90 | 1.15 | 3.4 | 1: 3.4 · 27: 3.2 · 8: 2.4 | Thu 2.6 |
| Marketzade | 141 | 1.97 | 0.4 | 23: 20.5 · 3: 14.0 · 10: 4.8 | Mon 5.1 · Thu 4.1 |
| Migros | 126 | 1.47 | 2.2 | 20: 5.8 · 24: 4.0 · 26: 3.9 | **Thu 4.9** |

- The start-of-month effect varies a lot from month to month: Gürmar's 1st holds 5% of the month's changes in April and
  49% in September; Kim's 0% in May and 79% in October. Many chains raise prices together at the start of September and
  October.
- Marketzade's peaks are one-off, store-wide price rises (23 March: 2,098 products, 97% increases; 3 September: 2,369
  products, 99% increases). None reverted within 90 days, so they are not sales, and no calendar predicts them.
- Most changes are increases (64–92% by chain); 1–32% revert to the old price within 90 days.
- Each day of the month is observed only 2–7 times per chain, so single-day peaks are noisy (Gürmar's 1st: 8.6%, 90%
  bootstrap interval 2.5–14.9%, n = 4).
- A trigger rule ("yesterday's change rate in the own store or among competitors was above the 90th training percentile")
  adds coverage only in proportion to the days it adds: bulk changes happen on the same day, not the next.

**Related literature:** no published work forecasts prices only on selected days. Closest: the UK ONS collects CPI prices on
one undisclosed index day per month; US and Australian chains start weekly promotions on Wednesday (a plausible mechanism
for the A101 and Migros weekday rules); Cavallo (2018); a Turkish firm survey (the median firm reviews prices monthly and
changes them four times a year); RBA RDP 2026-02 and Alvarez et al. (QJE 2019), which show that change frequency rises
with inflation. Calendar concentration therefore depends on the inflation regime.

**Limitations:** 2–6 starting points per chain, each day of the month observed 2–7 times; the long-horizon test is a
single 35-day split. Annual effects (January price increases, July wage adjustments) were never observed.

---

## 4. Category 1 forecasting baseline (price history only)

*By Arhan*

Code: `src/forecasting/` (`load_food.py`, `scenarios.py`, `run_baseline.py`, `report_baseline.py`, `metrics_all.py`)

### 4.1 Goal

A baseline without imputation that sees only the product's own past prices. Models added later (exogenous variables,
TÜİK weights, ML models) will be evaluated against this baseline. The values published by TÜİK were not given as input
to any model.

### 4.2 Product selection and scenarios

- **Products:** All Category 1 supermarkets, products that have a food subcategory code and were first seen no later
  than 31 August 2026 (82,714 products). Products added later were not considered.
- **Missing rate:** 1 − (number of days on which the product was observed) / (number of days on which the product's
  supermarket scraped anything), 1 February – 15 November.
- **Scenarios (product filter):** no filter; missing rate ≤ 90%; ≤ 80%; ≤ 75%; ≤ 70%.
- **Sampling:** Because training on all products would take ~10 hours, in each scenario **at most 300 products per
  4-digit subcategory** were randomly selected (seed 0). The samples of stricter scenarios overlap with those of looser
  ones. 4,434–4,463 products per scenario, 5,262 products in the union. The first pilot was run with 30 products per
  subcategory (the result pointed in the same direction).
- **Variants:** for each scenario, (a) left as NaN, (b) filled by linear regression (Section 2.4).

### 4.3 Train / test / validation split

The series runs from 1 February to 15 November 2026 (288 days). **Expanding window:** in each window the model was
trained once on all real observations from the start up to the end of training. Then, on the evaluation days, daily
**one-step-ahead** forecasts were made without re-estimating the parameters; each day's forecast uses the real values
up to that day.

| Window | Training | Evaluation |
|---|---|---|
| test1 | 1 Feb – 30 Apr | 1 May – 30 Jun |
| test2 | 1 Feb – 31 Aug | 1 Sep – 31 Oct |
| validation | 1 Feb – 31 Oct | 1 – 15 Nov |

- The planned "train 2 (July–August)" is not a separate segment; test2's training also includes May–June and
  July–August.
- Validation was not used to select hyperparameters (model orders are fixed; AutoARIMA selects the order only by the
  AIC on the training window). In practice it is a third forward test window.
- A product enters a window only if it has at least 10 real observations in the training window and at least one real
  price in the evaluation window.
- **Error was measured only on days with a real scraped price**; filled days are never targets.

### 4.4 Models

| Model | Definition | Note |
|---|---|---|
| persist_obs | Forecast = last real observation | No training; main reference |
| persistence | Forecast = last value of the series the model sees | Identical to persist_obs in the NaN variant; in the linear variant, the last value of the filled series |
| ARIMA | ARIMA(1,1,1), log price, no constant | statsmodels SARIMAX state-space; NaN days are skipped |
| SARIMA | SARIMA(1,1,1)(1,0,0,7) | Weekly seasonality |
| AutoARIMA | AIC grid p ∈ {0,1,2}, q ∈ {0,1}, d = 1 | My own grid instead of pmdarima |
| VARIMA | VARMAX(1,0), first difference of log price (= VARIMA(1,1,0)) | Groups of 3 products from the same subcategory |
| GARCH | GARCH(1,1), constant mean, log return | Price forecast = last price + mean return; volatility measured separately with QLIKE |

- SARIMAX was removed from the baseline: with no exogenous variable supplied it would be identical to SARIMA.
- Stationarity and invertibility were enforced. In the first run a few products blew up (error ~10⁸ %). Fits whose
  forecast moved more than a factor of e away from the last price, or that were non-finite, were rejected, fell back to
  persistence, and were counted.
  Number of rejected fits (product-window): in the NaN variant ARIMA 52, SARIMA 42, AutoARIMA 41, VARIMA 42; in the
  linear variant 45–165.
- Input: price history only. No date features, TÜİK weights or other variables.

### 4.5 Results: one-step log price error

Metric: mean absolute value of the log price forecast error (%), on the common days on which all models produce a
forecast. All three windows combined.

**Variant left as NaN**

| Scenario | Products | persistence | ARIMA | SARIMA | AutoARIMA |
|---|---|---|---|---|---|
| No filter | 3,718 | **0.978** | 1.353 | 1.409 | 1.325 |
| ≤ 90% | 3,974 | **0.990** | 1.363 | 1.421 | 1.331 |
| ≤ 80% | 4,111 | **0.980** | 1.349 | 1.407 | 1.319 |
| ≤ 75% | 4,121 | **0.975** | 1.340 | 1.398 | 1.312 |
| ≤ 70% | 4,203 | **0.972** | 1.337 | 1.394 | 1.309 |

**Variant filled by linear regression**

| Scenario | persist_obs | persistence (filled series) | ARIMA | SARIMA | AutoARIMA |
|---|---|---|---|---|---|
| No filter | 0.978 | 1.744 | 2.445 | 2.564 | 2.405 |
| ≤ 90% | 0.990 | 1.761 | 2.453 | 2.574 | 2.424 |
| ≤ 80% | 0.980 | 1.740 | 2.425 | 2.546 | 2.396 |
| ≤ 75% | 0.975 | 1.729 | 2.413 | 2.535 | 2.385 |
| ≤ 70% | 0.972 | 1.728 | 2.409 | 2.533 | 2.385 |

**By window (no filter)**

| Window | Products | persist_obs | ARIMA | SARIMA | AutoARIMA | AutoARIMA (linear fill) |
|---|---|---|---|---|---|---|
| test1 | 2,663 | **0.598** | 0.813 | 0.849 | 0.769 | 1.500 |
| test2 | 3,634 | **1.459** | 1.868 | 1.870 | 1.859 | 3.594 |
| validation | 3,637 | **0.609** | 1.070 | 1.245 | 1.013 | 1.425 |

Test2 (September–October) is the hardest window; in this period most chains raised prices across the board at the
start of the month.

The result is the same on the 3,510 products common to all five scenarios: persistence 0.962, AutoARIMA 1.309,
AutoARIMA with linear fill 2.370.

**GARCH and VARIMA** cannot produce a forecast for every product-day (GARCH needs at least 20 returns, and the VARIMA
group fit can fail). They were therefore compared on their own common days against persistence on the same days (NaN,
no filter):

| Model | Days | Model error | Persistence on the same days |
|---|---|---|---|
| GARCH | 70,592 | 1.379 | **1.048** |
| VARIMA | 25,006 | 1.340 | **1.148** |

**GARCH volatility forecast (QLIKE, lower is better):** in the NaN variant GARCH 8,400, constant variance 982. Because
most prices do not change at all for days on end, the conditional variance falls almost to zero. GARCH cannot be used
for volatility on this data.

### 4.6 All metrics (at the price level, TL)

Code: `src/forecasting/metrics_all.py` · All scenarios: `reports/model_metrics.csv`, `reports/model_metrics.html`

Forecast price = true price × exp(log error). R² (change): 1 − SSE/SST on the one-step price change; 0 means as good as
the "no change" forecast, negative means worse. R² (level) comes out at ~0.9 even for persistence because price
differences across products are large, so it does not discriminate between models.

**Table A: ARIMA family (no filter, 3,718 products, 152,933 product-days)**

| Model | Missing values | MAPE % | sMAPE % | RMSE (TL) | MSE | R² (level) | R² (change) | MSLE |
|---|---|---|---|---|---|---|---|---|
| Persistence | NaN | **1.27** | **0.92** | **119.0** | 14,155 | 0.915 | 0.000 | **0.0066** |
| ARIMA | NaN | 1.64 | 1.30 | 125.4 | 15,715 | 0.906 | −0.110 | 0.0071 |
| SARIMA | NaN | 1.69 | 1.35 | 126.0 | 15,870 | 0.905 | −0.121 | 0.0073 |
| AutoARIMA | NaN | 1.62 | 1.27 | 120.4 | 14,485 | 0.913 | −0.023 | 0.0072 |
| Persistence (filled series) | Linear | 4.24 | 1.63 | 267.4 | 71,514 | 0.571 | −4.05 | 0.0127 |
| ARIMA | Linear | 4.96 | 2.32 | 267.6 | 71,592 | 0.571 | −4.06 | 0.0138 |
| SARIMA | Linear | 5.06 | 2.44 | 267.6 | 71,629 | 0.570 | −4.06 | 0.0140 |
| AutoARIMA | Linear | 4.90 | 2.29 | 267.6 | 71,627 | 0.570 | −4.06 | 0.0135 |

**Table B: GARCH and VARIMA (each on its own days)**

| Model | Missing values | Products | Days | MAPE % | sMAPE % | RMSE (TL) | R² (change) | MSLE |
|---|---|---|---|---|---|---|---|---|
| GARCH | NaN | 1,936 | 70,592 | 1.40 | 1.34 | 39.5 | −0.020 | 0.0059 |
| Persistence (same days) | NaN | 1,936 | 70,592 | **1.06** | **1.01** | **39.2** | 0.000 | **0.0056** |
| VARIMA | NaN | 953 | 25,006 | 1.32 | 1.30 | 43.1 | −0.224 | 0.0064 |
| Persistence (same days) | NaN | 953 | 25,006 | **1.13** | **1.11** | **39.0** | 0.000 | **0.0058** |
| GARCH | Linear | 3,582 | 136,316 | 4.59 | 1.89 | 262.4 | −5.05 | 0.0135 |
| Persistence (same days) | Linear | 3,582 | 136,316 | **1.29** | **0.99** | **106.6** | 0.000 | **0.0070** |
| VARIMA | Linear | 2,346 | 62,555 | 6.56 | 2.35 | 76.8 | −6.40 | 0.0112 |
| Persistence (same days) | Linear | 2,346 | 62,555 | **1.05** | **0.99** | **28.2** | 0.000 | **0.0043** |

The RMSEs in Table B cannot be compared directly with Table A; the sets of days and products differ.

MASE was also computed but removed from the report: for products whose price is almost constant in the training window
the naive scale approaches zero and the average becomes meaningless.

### 4.7 Interpretation

- **No model beats persistence**, either by scenario or by window. In the NaN variant, the log error relative to
  persistence on the same days is ~17% higher for VARIMA, ~32% for GARCH, ~35% for AutoARIMA, ~38% for ARIMA and ~44%
  for SARIMA. On R² (change), the model closest to persistence is AutoARIMA (−0.023).
- Reason: supermarket prices do not change at all on most days, and when they do change, they move in steps (start of
  month, flyer day) with a large jump. Linear time-series models cannot anticipate these jumps, and on the days in
  between they predict small but unnecessary movements.
- **Leaving NaN is better than linear filling in every model.** State-space models skip empty days naturally.
- **The missing-rate threshold does not matter:** persistence error lies in the range 0.972–0.990.
- This result is consistent with the literature (Section 10).

---

## 5. Main comparison metric: subclass inflation rates (against TÜİK)

*By Arhan*

### 5.1 Why this metric

The metric in Section 4 is the daily forecast error of individual product prices. From the standpoint of measuring
inflation this is an indirect measure: a model forecasting a product's price for tomorrow well does not mean that it
measures that subcategory's monthly inflation well. Since the project's actual aim is inflation, we use the following
as the main comparison metric:

> From web prices, compute the monthly inflation rate for each COICOP 2018 subclass (5-digit) **using TÜİK's method**,
> and compare it with the monthly change published by TÜİK for that subclass.

The values published by TÜİK were not given as input to any calculation; they serve only as the evaluation target.

### 5.2 Official data

- Source: TÜİK Data Portal, "CPI monthly and annual rates of change by COICOP 2018 subclasses" (2025 = 100), retrieved
  from the portal on 3 December 2026.
- 49 five-digit food and non-alcoholic beverage subclasses (0111x – 0123x) + headline CPI, February – November 2026.
- File: `data/processed/tuik_subclass_mom.csv` (`src/forecasting/tuik_official.py`).
- Headline CPI monthly %: Feb 2.96, Mar 1.94, Apr 4.18, May 1.71, Jun 0.99, Jul 1.78, Aug 1.84, Sep 1.84, Oct 2.58,
  Nov 1.11. (August and September both appear as 1.84 on the portal.)
- Subclass weights: TÜİK 2026 basket weights (`tuik_config.WEIGHT_TREE`, total basket = 100).

### 5.3 How subclass inflation was computed on the web side

TÜİK method (the `turkey_inflation.py` calculator in the InflationResearchStudy repo, function `_tuik_cpi`):

1. **Monthly price:** for each (supermarket, product), the mean of the daily prices within the month.
2. **Price relative:** `p(m) / p(m−1)` for each (supermarket, product) present in two consecutive months. Relatives
   outside [0.5, 2] are treated as scraping errors and dropped.
3. **Elementary index (7-digit item):** Jevons, i.e. the geometric mean of the relatives:
   `I_kalem = exp( ortalama( log(p_m / p_{m−1}) ) )`.
4. **Subclass (5-digit):** the mean of the items (TÜİK does not publish item weights).
5. **Higher levels:** subclasses are aggregated with TÜİK basket weights; the weight of a subclass with no data is
   redistributed to the others at the higher level.

Three web indices were compared:

| Index | Data | Missing days |
|---|---|---|
| **Team** | The team's `turkey_cpi_monthly_<ay>.csv` outputs, all products, with the team's product matching | Ignored in the monthly mean |
| **Raw** | Our scraped food panel (`food_scraped.parquet`), ~121 thousand products with a 7-digit code | Ignored in the monthly mean |
| **Forward fill (FF)** | Same panel | Filled with the last real price (from the first observation onwards, never backward) |

No model was trained; this section directly measures how close the data are to TÜİK.

### 5.4 Error measures

For each subclass-month, difference = web monthly change − TÜİK monthly change (percentage points).

- **Mean absolute difference (MAE):** the mean of the absolute value of the difference.
- **Median absolute difference:** a summary robust to outliers.
- **Weighted mean absolute difference:** MAE weighted by the subclass's TÜİK basket weight.
- **Mean signed difference (bias):** if negative, the web shows lower inflation than TÜİK.
- **Correlation:** between the web and TÜİK monthly changes, pooling all class-months.
- **Sign agreement:** whether the web and TÜİK move in the same direction (increase/decrease).
- **Benchmarks:** "inflation = 0" (price persistence: prices do not change) and "last month's official change"
  (inflation persistence).
Period: March – November 2026 (9 months × 49 subclasses = 441 class-months). For November, the web data cover
only 1–15 November, whereas TÜİK covers the whole month.

### 5.5 Overall result

| Index | Class-months | Mean abs. difference | Median abs. difference | Weighted mean abs. difference | Mean signed difference | Correlation | Sign agreement % |
|---|---|---|---|---|---|---|---|
| Team's web index | 384 | 4.14 | 1.84 | 3.78 | -0.35 | 0.16 | 71 |
| Our panel, raw | 393 | 4.23 | 1.97 | 3.81 | -0.32 | 0.17 | 70 |
| Our panel, forward fill | 441 | 3.88 | 1.85 | 3.73 | -0.64 | 0.25 | 71 |
| Benchmark: inflation = 0 | 441 | 4.21 | 2.07 | 4.15 | -1.67 | – | – |
| Benchmark: last month's official change | 441 | 5.40 | 2.43 | 5.03 | 0.31 | 0.15 | 65 |

**Reading:**
- All three web indices are on average ~4 pp away from TÜİK; the median difference is ~1.9 pp. A few extreme
  class-months pull the mean up.
- **Forward fill is the best** (MAE 3.88, correlation 0.25) and covers all 441 class-months. The raw panel and the
  team's index cover fewer class-months because there are no data in July–August.
- **The "inflation = 0" benchmark is 4.21.** The raw panel (4.23) does not beat this benchmark; forward fill (3.88)
  beats it by only ~8%. This shows that, at the subclass level, the web data are not very close to TÜİK.
- The "last month's official change" benchmark is the worst (5.40): monthly subclass changes fluctuate a great deal
  from month to month.
- The bias is negative: the web data show on average 0.3–0.6 pp lower inflation than TÜİK.
- The earlier interim report gave "4.41 vs 4.73" for the team index; that comparison covered only the class-months
  in April–November for which the team index had a value. The table here uses the whole March–November period.

### 5.6 By month

The TÜİK and web columns are averages of the subclasses weighted by TÜİK weights (an approximation of food group
inflation); the MAE columns are the mean absolute difference at subclass level.

| Month | TÜİK (weighted) | Team | Raw | Forward fill | Team MAE | Raw MAE | FF MAE | Team coverage | FF correlation |
|---|---|---|---|---|---|---|---|---|---|
| March | 1.64 | 1.57 | 1.78 | 1.72 | 2.26 | 2.25 | 2.26 | 100% | 0.61 |
| April | 3.51 | 1.24 | 1.21 | 0.55 | 2.39 | 2.48 | 2.73 | 100% | 0.48 |
| May | 0.69 | 1.45 | 1.23 | 0.79 | 3.89 | 3.74 | 3.98 | 100% | 0.50 |
| June | 0.98 | 1.00 | 1.12 | 0.14 | 6.03 | 5.93 | 6.52 | 100% | 0.45 |
| July | 1.47 | 2.95 | 2.74 | 0.00 | 7.32 | 6.89 | 4.31 | 41% | 0.18 |
| August | 0.40 | 2.92 | 2.35 | 1.35 | 7.84 | 8.64 | 3.55 | 43% | 0.13 |
| September | 0.13 | 0.64 | 0.63 | 1.10 | 3.60 | 3.55 | 3.76 | 100% | 0.39 |
| October | 3.92 | 1.64 | 1.52 | 1.61 | 4.42 | 4.45 | 4.27 | 100% | 0.22 |
| November (1–15 web) | 2.33 | 1.10 | 1.02 | 1.61 | 3.49 | 3.57 | 3.52 | 100% | 0.19 |

**Reading:**
- **March is the best month:** weighted food inflation is 1.64 for TÜİK and 1.57–1.78 for the web; the subclass
  correlation is 0.61.
- **In April and October the web misses TÜİK's large jumps** (April TÜİK 3.51, web 0.55–1.24; October TÜİK 3.92,
  web 1.52–1.64). In these months fresh fruit and vegetables rose sharply in TÜİK.
- **June–August is weak:** most supermarkets were not scraped. In the team index, only 41–43% of subclasses have a
  value in July–August.
- **Forward fill's value of 0.00 in July is an artefact.** There are almost no new prices in July; forward fill
  carries June's last prices forward and inflation comes out as zero. When new prices arrive in August–September,
  the accumulated increase is written into those months. Forward fill's low July–August MAE (4.31 and 3.55) comes
  largely from the fact that a "zero inflation" forecast is more accurate in those months than a noisy small sample.
- In November the web sees only 1–15 November; changes in the second half of the month are missing.

### 5.7 Fresh fruit and vegetables vs. other food

The fresh fruit (0116x) and fresh vegetable (0117x) subclasses are seasonal and very volatile. Looking at them
separately from other food and beverages:

| Group | Subclasses | Index | Class-months | Mean abs. difference | Median | Correlation |
|---|---|---|---|---|---|---|
| other food and beverages | 35 | team | 270 | 2.23 | 1.50 | 0.24 |
| other food and beverages | 35 | raw | 278 | 2.40 | 1.51 | 0.20 |
| other food and beverages | 35 | forward fill | 315 | 2.16 | 1.61 | 0.32 |
| fresh fruit and vegetables | 14 | team | 114 | 8.67 | 4.56 | 0.16 |
| fresh fruit and vegetables | 14 | raw | 115 | 8.63 | 5.20 | 0.19 |
| fresh fruit and vegetables | 14 | forward fill | 126 | 8.18 | 4.60 | 0.26 |

| Group | Mean absolute value of TÜİK monthly change | Standard deviation of TÜİK monthly change |
|---|---|---|
| other food and beverages | 2.51 | 3.04 |
| fresh fruit and vegetables | 8.47 | 13.84 |

**Reading:**
- **Most of the difference comes from fresh fruit and vegetables.** In these 14 subclasses the mean absolute
  difference is ~8–9 pp; in the other 35 subclasses it is ~2.2 pp.
- For fresh fruit and vegetables, TÜİK's monthly change can reach 50–70% in a single month (standard deviation
  ~14 pp). The fruit and vegetable products in the web data (packaged, specific supermarkets) do not track TÜİK's
  open-market and greengrocer prices.
- For other food the forward fill correlation is 0.32; still low, but clearly better than for fresh products.

### 5.8 By subclass

March–November averages for each subclass. "0 benchmark MAE" = mean absolute value of TÜİK's monthly change (the
error we would make by saying prices do not change). The FF correlation is computed over the 9-month series.

| Code | Subclass | Weight | TÜİK mean monthly % | FF mean monthly % | Team MAE | Raw MAE | FF MAE | 0 benchmark MAE | FF correlation |
|---|---|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 0.84 | 1.10 | 0.91 | 1.05 | 1.08 | 1.28 | 0.42 |
| 01112 | Flour of cereals | 0.360 | 1.67 | 1.26 | 2.33 | 2.25 | 2.35 | 2.39 | -0.11 |
| 01113 | Bread and bakery products | 3.387 | 1.71 | 0.83 | 1.46 | 1.41 | 1.38 | 1.71 | -0.14 |
| 01114 | Breakfast cereals | 0.028 | 2.94 | 1.45 | 2.80 | 2.99 | 3.37 | 4.26 | 0.60 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 1.91 | 1.32 | 2.96 | 2.98 | 2.10 | 2.58 | 0.41 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 1.52 | 0.88 | 2.55 | 2.65 | 2.26 | 2.63 | 0.60 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 1.46 | 1.46 | 1.44 | 1.43 | 1.60 | 1.58 | -0.01 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 2.24 | 0.67 | 2.53 | 2.52 | 1.92 | 2.24 | 0.68 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 1.66 | 1.35 | 1.46 | 1.46 | 1.92 | 1.95 | -0.30 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | 0.01 | -0.52 | 5.77 | 5.43 | 4.14 | 4.46 | 0.38 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 2.16 | 1.86 | 4.57 | 4.52 | 3.71 | 3.52 | -0.10 |
| 01141 | Raw and whole milk | 0.520 | 1.80 | 1.25 | 0.64 | 0.76 | 1.11 | 1.83 | 0.53 |
| 01142 | Skimmed milk | 0.056 | 2.10 | 0.64 | 1.56 | 3.76 | 1.57 | 2.20 | 0.58 |
| 01143 | Other milks and cream | 0.053 | 1.49 | 0.94 | 1.52 | 1.46 | 1.66 | 2.18 | 0.58 |
| 01145 | Cheese | 1.497 | 2.48 | 1.31 | 1.10 | 1.26 | 1.35 | 2.48 | -0.02 |
| 01146 | Yoghurt and similar products | 0.491 | 2.07 | 1.00 | 2.12 | 2.11 | 1.56 | 2.35 | 0.83 |
| 01147 | Milk-based desserts and beverages | 0.058 | 1.86 | 1.17 | 1.18 | 3.66 | 1.49 | 2.07 | 0.33 |
| 01148 | Eggs | 0.601 | 1.37 | 0.47 | 4.09 | 4.25 | 6.40 | 6.86 | 0.54 |
| 01151 | Vegetable oils | 0.996 | 0.85 | 0.92 | 1.77 | 1.78 | 1.76 | 2.22 | 0.47 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 1.98 | 1.24 | 1.12 | 1.16 | 1.49 | 2.06 | 0.29 |
| 01153 | Margarine | 0.073 | 2.37 | 1.65 | 2.83 | 2.69 | 3.19 | 3.71 | 0.69 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 2.65 | 0.96 | 10.42 | 11.01 | 9.78 | 10.07 | 0.45 |
| 01162 | Citrus fruits, fresh | 0.270 | -1.06 | 0.72 | 14.98 | 14.90 | 11.70 | 11.49 | -0.31 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -3.09 | 0.09 | 4.71 | 4.53 | 4.21 | 4.40 | 0.35 |
| 01164 | Berries, fresh | 0.056 | -2.09 | 0.66 | 6.84 | 6.72 | 7.00 | 6.69 | -0.39 |
| 01165 | Other fruits, fresh | 0.362 | 4.22 | 0.05 | 15.24 | 15.68 | 16.91 | 16.65 | -0.18 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 1.57 | 0.48 | 2.69 | 2.80 | 1.93 | 1.77 | -0.28 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 0.77 | 0.42 | 0.41 | 0.48 | 0.66 | 0.88 | -0.20 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 5.63 | 1.78 | 18.87 | 17.99 | 15.08 | 16.88 | 0.43 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | -0.00 | 1.51 | 13.84 | 13.87 | 14.96 | 15.74 | 0.53 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -2.54 | 1.37 | 9.95 | 9.56 | 8.80 | 9.04 | 0.53 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 4.99 | 0.99 | 8.30 | 7.87 | 9.78 | 9.74 | -0.36 |
| 01175 | Tubers | 0.352 | 7.84 | 1.57 | 10.78 | 10.63 | 11.70 | 11.50 | -0.54 |
| 01176 | Pulses | 0.217 | 1.34 | 0.78 | 1.30 | 2.48 | 0.96 | 1.57 | 0.71 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 1.99 | 1.22 | 1.22 | 1.20 | 1.05 | 2.17 | 0.63 |
| 01181 | Sugar | 0.354 | 2.44 | 1.59 | 1.59 | 1.53 | 1.53 | 2.54 | 0.69 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 1.62 | 1.01 | 1.21 | 1.65 | 1.57 | 2.07 | 0.11 |
| 01184 | Nut purées, nut butters and… | 0.064 | 0.87 | 0.70 | 1.64 | 1.67 | 0.92 | 1.07 | 0.30 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | 0.73 | 0.60 | 3.09 | 3.14 | 3.06 | 2.99 | 0.14 |
| 01186 | Ice, ice cream and sorbet | 0.213 | 0.14 | -0.08 | 2.34 | 2.80 | 2.15 | 2.39 | 0.39 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 1.74 | 1.04 | 3.25 | 3.29 | 2.57 | 2.67 | 0.35 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 1.94 | 2.07 | 1.81 | 1.83 | 2.12 | 2.63 | 0.40 |
| 01192 | Baby food | 0.088 | 1.40 | 1.42 | 2.05 | 2.28 | 2.18 | 1.74 | 0.27 |
| 01193 | Salt, condiments and sauces | 0.132 | 2.69 | 1.46 | 2.16 | 2.08 | 2.00 | 2.69 | -0.22 |
| 01194 | Spices, culinary herbs and… | 0.175 | 1.60 | 0.96 | 1.69 | 1.94 | 1.80 | 2.00 | 0.11 |
| 01199 | Other food products n.e.c.… | 0.069 | 1.14 | 1.09 | 1.95 | 1.88 | 1.97 | 1.44 | -0.54 |
| 01210 | Fruit and vegetable juices | 0.183 | 1.61 | 1.21 | 0.54 | 1.29 | 1.34 | 1.61 | -0.33 |
| 01220 | Coffee | 0.337 | 1.44 | 0.90 | 5.17 | 4.35 | 1.94 | 1.82 | 0.12 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 3.63 | 1.55 | 1.80 | 2.48 | 3.07 | 3.71 | -0.46 |

**Reading:**
- **The smallest differences** are for shelf-stable, processed products: nuts (01168, 0.66 pp), pulses (01176),
  processed vegetable products (01179), cereals (01111), milk (01141), cheese (01145), bread and bakery products
  (01113). However, for some of these TÜİK itself moves little; the "0 benchmark" difference is also small.
- **The largest differences** are for fresh fruit and vegetables (01165, 01171, 01172, 01162, 01175, 01174, 01161,
  01173; 9–17 pp), eggs (01148, 6.4), stone fruits (01163) and fish (01131, 01133).
- **Forward fill beats its "0 benchmark" in 37 of the 49 subclasses and fails in 12.** Most of the subclasses where
  it fails are fresh fruit and vegetables; the others are dried fruit (01167), coffee (01220), baby food (01192),
  chocolate (01185), processed fish (01133), processed meat (01123) and other food (01199).
- The 9-month correlation by subclass varies widely (between −0.54 and 0.83); yoghurt (0.83), pulses (0.71),
  sugar (0.69) and margarine (0.69) are tracked best. With 9 observations the correlation is also noisy.

### 5.9 Cumulative inflation: March – November 2026

Total price increase of each subclass obtained by chaining the monthly changes (from end of February = 100 to
November). No cumulative value was computed for series missing a month (–).

| Code | Subclass | Weight | TÜİK Mar–Nov % | Forward fill % | Raw % | Difference (FF − TÜİK) |
|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 7.7 | 10.3 | – | 2.6 |
| 01112 | Flour of cereals | 0.360 | 15.9 | 11.9 | – | -3.9 |
| 01113 | Bread and bakery products | 3.387 | 16.3 | 7.7 | 7.7 | -8.6 |
| 01114 | Breakfast cereals | 0.028 | 29.1 | 13.8 | – | -15.3 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 18.3 | 12.5 | 1.0 | -5.8 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 14.2 | 8.2 | 13.7 | -6.0 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 13.8 | 13.9 | 5.2 | 0.0 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 21.7 | 6.1 | – | -15.6 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 15.8 | 12.8 | – | -3.1 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | -1.5 | -4.7 | – | -3.2 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 20.4 | 18.0 | – | -2.4 |
| 01141 | Raw and whole milk | 0.520 | 17.3 | 11.8 | – | -5.5 |
| 01142 | Skimmed milk | 0.056 | 20.3 | 5.8 | – | -14.5 |
| 01143 | Other milks and cream | 0.053 | 14.0 | 8.8 | 12.2 | -5.2 |
| 01145 | Cheese | 1.497 | 24.6 | 12.4 | – | -12.2 |
| 01146 | Yoghurt and similar products | 0.491 | 20.0 | 9.3 | 19.6 | -10.7 |
| 01147 | Milk-based desserts and beverages | 0.058 | 17.9 | 11.0 | 39.9 | -6.9 |
| 01148 | Eggs | 0.601 | 9.8 | 4.3 | – | -5.5 |
| 01151 | Vegetable oils | 0.996 | 7.7 | 8.6 | 8.7 | 0.9 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 19.1 | 11.7 | – | -7.5 |
| 01153 | Margarine | 0.073 | 22.3 | 15.6 | – | -6.6 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 19.7 | 9.0 | 17.8 | -10.7 |
| 01162 | Citrus fruits, fresh | 0.270 | -17.2 | 6.7 | 44.1 | 23.9 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -25.3 | 0.8 | 11.5 | 26.1 |
| 01164 | Berries, fresh | 0.056 | -19.4 | 6.1 | 7.6 | 25.4 |
| 01165 | Other fruits, fresh | 0.362 | 19.0 | 0.4 | -19.6 | -18.6 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 14.7 | 4.4 | – | -10.3 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 7.2 | 3.8 | – | -3.3 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 28.3 | 16.5 | – | -11.8 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | -17.2 | 13.8 | 41.4 | 31.0 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -25.0 | 12.9 | – | 37.9 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 46.0 | 9.3 | 21.1 | -36.7 |
| 01175 | Tubers | 0.352 | 80.5 | 15.0 | – | -65.5 |
| 01176 | Pulses | 0.217 | 12.6 | 7.2 | – | -5.4 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 19.4 | 11.5 | 10.8 | -7.8 |
| 01181 | Sugar | 0.354 | 23.9 | 15.1 | – | -8.8 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 15.4 | 9.4 | 8.2 | -6.0 |
| 01184 | Nut purées, nut butters and… | 0.064 | 8.0 | 6.4 | – | -1.6 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | 6.2 | 5.5 | 10.4 | -0.7 |
| 01186 | Ice, ice cream and sorbet | 0.213 | 0.9 | -0.7 | 1.1 | -1.6 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 16.2 | 9.7 | – | -6.5 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 18.5 | 20.1 | – | 1.6 |
| 01192 | Baby food | 0.088 | 13.0 | 13.5 | 21.9 | 0.5 |
| 01193 | Salt, condiments and sauces | 0.132 | 26.7 | 13.9 | – | -12.8 |
| 01194 | Spices, culinary herbs and… | 0.175 | 15.2 | 8.9 | – | -6.3 |
| 01199 | Other food products n.e.c.… | 0.069 | 10.5 | 10.2 | – | -0.2 |
| 01210 | Fruit and vegetable juices | 0.183 | 15.3 | 11.4 | 9.5 | -3.9 |
| 01220 | Coffee | 0.337 | 13.5 | 8.3 | 34.8 | -5.2 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 37.2 | 14.8 | 17.6 | -22.5 |

Mean absolute value of the cumulative difference (forward fill): **10.9 pp**, median 6.5 pp; correlation 0.41 (49 subclasses).

**Reading:** At the cumulative level the relationship between the web and TÜİK is stronger than at the monthly
level, but the absolute difference is large: the monthly differences accumulate. This table shows how well the web
data capture the 9-month inflation level at the subclass level.

### 5.10 Product exclusion thresholds are irrelevant for this metric too

`index_fill_vs_tuik.py`, with the missing-share thresholds from Section 4 (product-level filter):

| Fill | Scenario | Products | Class-months | Mean abs. difference | Median | Correlation | Sign agreement |
|---|---|---|---|---|---|---|---|
| raw | no filter | 121,019 | 393 | 4.23 | 1.97 | 0.17 | 70% |
| raw | ≤ 90% | 109,254 | 393 | 4.22 | 1.96 | 0.17 | 70% |
| raw | ≤ 80% | 103,099 | 392 | 4.21 | 1.95 | 0.18 | 69% |
| raw | ≤ 75% | 100,386 | 392 | 4.19 | 1.95 | 0.18 | 70% |
| raw | ≤ 70% | 96,050 | 391 | 4.18 | 1.93 | 0.19 | 69% |
| forward fill | no filter | 121,019 | 441 | **3.88** | 1.85 | **0.25** | 71% |
| forward fill | ≤ 90% | 109,254 | 441 | 3.88 | 1.88 | 0.25 | 71% |
| forward fill | ≤ 80% | 103,099 | 441 | 3.88 | 1.89 | 0.25 | 71% |
| forward fill | ≤ 75% | 100,386 | 441 | 3.88 | 1.89 | 0.26 | 71% |
| forward fill | ≤ 70% | 96,050 | 441 | 3.89 | 1.84 | 0.25 | 71% |

Dropping products with many missing days does not change how close subclass inflation is to TÜİK (at most 0.05 pp).

### 5.11 Largest deviations (team index)

| Month | Code | Subclass | Web % | TÜİK % | Difference |
|---|---|---|---|---|---|
| October | 01171 | Leafy or stem vegetables | 1.70 | 71.79 | −70.09 |
| June | 01165 | Other fruits, fresh | −2.23 | 54.26 | −56.49 |
| June | 01175 | Tubers | 2.48 | 44.55 | −42.07 |
| June | 01172 | Vegetables cultivated for their fruit | −3.39 | −37.64 | 34.25 |
| August | 01162 | Citrus fruits, fresh | 15.56 | −17.92 | 33.48 |
| August | 01220 | Coffee | 32.62 | 0.64 | 31.98 |
| October | 01165 | Other fruits, fresh | −2.52 | 27.82 | −30.34 |
| July | 01162 | Citrus fruits, fresh | 16.25 | −12.97 | 29.22 |

Coffee in August (+32.6%) most likely stems from a price jump in a few products in a month with few products, or
from a product matching error; it should be checked separately.

### 5.12 Important note: this metric and the forecasting models

One-step-ahead forecasts track the actual price almost exactly; aggregated to a month they again yield the web
index. Therefore this section measures how close the web data are to TÜİK, not the success of a forecasting model.
To measure the models' inflation forecasting skill with this metric, one needs to make **multi-step** forecasts from
the start of the month (e.g. forecasting all October prices on 1 October), compute October subclass inflation, and
compare it against TÜİK with the benchmarks above. This has not been done yet.

This metric also has an upper bound: if the web data themselves are ~4 pp away from TÜİK, a model that forecasts web
prices cannot get much closer to TÜİK than that. The coverage of the data (especially June–July and fresh products)
needs to be improved first.

---

## 6. Daily food index: ARIMA, VARIMA and GARCH

*By Onur*

Code: `src/forecasting/build_index.py`, `models.py`, `run.py` · Details: `docs/forecasting.md` · Outputs:
`reports/forecasting/` · Data: 24 chains, `01_Food`, 20 February – 5 November 2026 · Run: 6 November 2026 (with re-coded
subcategories). Moved from the `InflationResearchStudy` repository to this one on 18 November.

Section 4 forecasts individual product prices. This section models **a single daily food price index** built from the
products, and its daily log returns.

### 6.1 Summary

| Question | Answer |
|---|---|
| Best univariate model | **SARIMA(2,0,1)(1,0,0)₇ + constant** on daily returns (ARIMA(2,1,1) with drift plus a weekly AR term on the log index), chosen by BIC |
| What it says | Daily food inflation = **a drift of 0.042% per day (about 1.3% per month) + noise + a mild day-of-week effect** (weekly AR coefficient 0.19) |
| 7-day forecast (to 12 November) | **+0.45%** |
| 30-day forecast (to 5 December) | **+1.47%** (95% band −0.21 … +3.14) |
| Forecast November m/m food inflation | **+1.35%** (95% band −0.25 … +3.04) |
| VAR / VARMA (4 stores), 30 days | +1.80% (VAR(4)) / +1.50% (VARMA(1,1)); consistent with ARIMA |
| Cross-store dynamics | **None robust.** BIC chooses 0 lags; no Granger test survives a multiple-testing correction (smallest p = 0.046) |
| GARCH | **No volatility clustering.** ARCH-LM p = 0.66; every fitted ARCH coefficient is exactly 0 |
| Backtest | At 30 days ARIMA has **36% lower RMSE than a random walk**, but **the historical mean is as good or better at every horizon** (1.32 vs 1.35 pp at 30 days) |

**Bottom line:** with about 8.5 months of data, a 2.5-month scraping gap and few stores in some periods, the honest
forecast is "recent drift ± uncertainty". ARIMA formalises it and adds a small weekly effect, but does not beat the plain
mean. VARIMA and GARCH add no predictive value on this sample; they are useful as diagnostics showing that there are no
lead–lag or volatility regimes to exploit.

### 6.2 Data and coverage

1,910 dated store-day CSV files; 1,857 price comparisons (88 monthly anchor links, 1,769 within-month comparisons);
median 3,918 matched products per comparison. On average 58% of products carry a TÜİK 5-digit subclass (45% before
re-coding); 84% of comparisons use the subclass-weighted formula.

| Period | Avg. stores per day | Used for |
|---|---|---|
| **Segment A**: 22 Feb – 2 Jun (101 days) | 11.0 | ARIMA, robustness check for GARCH |
| 3 Jun – 11 Aug (71 days) | **1–2** (almost only Gürmar) | **masked** (set to missing) |
| **Segment B**: 12 Aug – 5 Nov (86 days) | 12.6 | ARIMA, GARCH, VAR/VARMA |

Days with fewer than 3 stores are set to missing rather than deleted; ARIMA's Kalman filter skips them. GARCH and VAR need an
unbroken series, so they use Segment B only. (Filling this gap: Section 2.5.)

### 6.3 Index construction

**Two-stage Jevons at store level.** For store *m* between dates 0 and *t*, products are matched on their normalised name:

$$J_{m,c} = \exp\Big(\tfrac{1}{n_c}\sum_{i\in c}\log\tfrac{p_{i,t}}{p_{i,0}}\Big)\quad(n_c\ge 3),\qquad
R_m = \frac{\sum_c W_c\,J_{m,c}}{\sum_c W_c}$$

$W_c$ is the TÜİK 2026 weight of 5-digit subclass *c*. If fewer than 40% of products are classified, an unweighted Jevons
over all matched products is used.

**Monthly anchoring.** Every store-day is compared **directly** with the store's first observation of the month (its
*anchor*); the anchors are chained month to month (the same idea as HICP's fixed within-year base). Plain day-to-day
chaining was tried first and **failed badly**:

| Store | Day-to-day chain, old ±80% filter | Day-to-day chain, symmetric filter | Direct first-vs-last |
|---|---|---|---|
| Macrocenter | −39.4% | +4.1% | +2.7% |
| Migros | −11.3% | +9.3% | +18.7% |
| CarrefourSA | −6.8% | +1.0% | +17.5% |
| HappyCenter | −31.5% | −3.7% | +6.0% |

1. **The upstream outlier rule `|p₁/p₀ − 1| ≤ 80%` was asymmetric in logs:** it kept a −50% promotion but dropped the +100%
   rebound, so every chained index drifted down. We use $|\log r| \le \log 1.8$. **This bug was fixed in
   `turkey_inflation.py` on 6 November 2026** and `Final_Reports` were regenerated.
2. Even with a symmetric filter, daily chaining of promotion-heavy chains drifts down (chain drift); monthly anchoring
   removes most of it.

**From stores to the aggregate.** Each store's log index is linearly interpolated over missing days (gaps ≤ 45 days) and
differenced into daily returns; the aggregate return is the branch-count-weighted mean over the stores observed that day.
An equal-weight index is also produced.

**Check against the upstream monthly figures** (`Final_Reports/turkey_inflation_summary.csv`, 6 November):

| Month | Ours, branch-wt | Ours, equal-wt | Upstream Carli | Upstream Dutot |
|---|---|---|---|---|
| Mar 2026 | 1.42% | 1.59% | 2.70% | 1.44% |
| Apr 2026 | 0.10% | 1.41% | 2.26% | 2.53% |
| May 2026 | 1.17% | 1.98% | 1.44% | 0.87% |
| Sep 2026 | 1.97% | 1.15% | – | – |
| Oct 2026 | 1.94% | 1.92% | – | – |

Our Jevons index sits below Carli (expected: Carli is biased upward) and in the same range as Dutot. The branch-weighted
April figure (0.10%) is low because A101, which carries most of the weight, barely moved in April.

### 6.4 Method

All models are fitted on daily % log returns $r_t = 100\,\Delta\log I_t$.

**Stationarity:** the log index is non-stationary in both segments (ADF p 0.37 / 0.81, KPSS p ≤ 0.01); returns are
stationary (ADF p < 0.001, KPSS p ≥ 0.10). Returns are therefore modelled with d = 0 (ARIMA(p,1,q) on the log level).

**ARIMA.** Grid p, q ∈ {0..3}, d ∈ {0,1} and a weekly seasonal AR term (s = 7). The lag-7 ACF in Segment B is **0.35**,
above the 95% band (0.21). AIC picks ARMA(3,3), but its AR and MA roots nearly cancel (over-fitting). BIC picks
**SARIMA(2,0,1)(1,0,0)₇**, which we use; without the weekly term it is only 0.14 BIC points worse.

| Parameter | Estimate | s.e. | p |
|---|---|---|---|
| μ (drift, % per day) | **0.0420** | 0.0101 | < 0.001 |
| φ₁ | 0.834 | 0.111 | < 0.001 |
| φ₂ | −0.173 | 0.104 | 0.095 |
| θ₁ | −0.900 | 0.071 | < 0.001 |
| Φ₁ (weekly, lag 7) | **0.190** | 0.083 | 0.022 |
| σ² | 0.122 (σ = 0.35% per day) | | |

φ₁ ≈ −θ₁: the AR and MA parts largely offset each other. What remains is the drift plus a weekly echo (a price move on a
given weekday is partly repeated a week later, consistent with weekly promotion cycles). Residuals are white noise:
Ljung–Box p = 0.46 / 0.12 / 0.18 at lags 7 / 14 / 21.

**VARIMA.** Daily returns of **A101, Migros, Macrocenter and Gürmar** (12 Aug – 4 Nov, 85 observations; all I(0), so VARMA).
AIC and FPE choose 4 lags, **BIC and HQIC choose 0**. VAR(4) means 64 lag coefficients on 85 observations; BIC's answer, "no
exploitable dynamics", is the safer reading. In the VARMAX comparison VARMA(1,1) is best by AIC and VMA(1) by BIC.

**GARCH.** Three variants on the ARIMA residuals: GARCH(1,1) with normal errors, GARCH(1,1) with Student-t errors,
GJR-GARCH(1,1) with Student-t errors.

**Backtest.** Rolling origin: training on the first 70% of days (to about 20 September), refit every 2 days, scoring the
cumulative 1/7/30-day change; windows containing masked days are not scored. Benchmarks: random walk (change = 0),
historical mean return × h, last-30-day mean × h. Interval coverage from 300 simulated ARIMA paths per origin, with and
without GARCH rescaling.

### 6.5 Results

![Index and forecast](reports/forecasting/figures/index_forecast.png)

| Horizon | Date | Index | Cumulative change | 80% band | 95% band |
|---|---|---|---|---|---|
| last obs. | 5 Nov | 112.35 | – | – | – |
| 7 days | 12 Nov | 112.85 | +0.45% | 111.94 – 113.70 | 111.48 – 114.17 |
| to 1 Dec | 1 Dec | 113.80 | +1.29% | 112.63 – 115.01 | 112.01 – 115.70 |
| 30 days | 5 Dec | 114.00 | **+1.47%** | 112.76 – 115.23 | 112.11 – 115.88 |

The index rose **+12.3%** from 20 February to 5 November (branch-weighted; +16.7% equal-weighted). November 2026 m/m food
inflation (1 Nov → 1 Dec, first 5 days observed): **+1.35%** (95%: −0.25 … +3.04). TÜİK's November food inflation was
published later; as the weighted subclass average in Section 5.6 it is 2.33%.

**VARIMA: who leads whom?** 12 Granger tests from the VAR(4), Bonferroni threshold 0.004:

| Cause → Effect | F | p |
|---|---|---|
| Gürmar → A101 | 2.46 | 0.046 |
| Gürmar → Migros | 2.08 | 0.083 |
| A101 → Migros | 1.84 | 0.12 |
| all other pairs | ≤ 1.83 | ≥ 0.12 |

**No pair is significant after correction.** In the first run Migros → A101 was significant (p = 0.0006); it disappeared once
products were weighted by their real subcategory codes, so it was an artefact. Impulse responses wiggle around zero
(±0.1% per day).

![Impulse responses](reports/forecasting/figures/var_irf.png)

**GARCH: is there a volatility regime?**

| Segment | Model | α | β | α+β | α p | BIC |
|---|---|---|---|---|---|---|
| B | **GARCH(1,1)-normal** (best BIC) | **0.000** | 0.990 | 0.99 | 1.00 | 403.5 |
| B | GARCH(1,1)-t | 0.000 | 0.934 | 0.93 | 1.00 | 405.5 |
| B | GJR-GARCH(1,1)-t | 0.000 | 0.922 | 0.93 | 1.00 | 409.9 |
| A | GARCH(1,1)-t | 0.070 | 0.930 | 1.00 | 1.00 | 587.0 |

ARCH-LM (7 lags) p = 0.66 (B) and 0.72 (A): no conditional heteroskedasticity. In B, α is exactly 0 in every variant and the
model collapses to constant volatility (σ ≈ 0.17–0.19% per day). The fit in A is degenerate (α+β = 1, α insignificant).

**Backtest, RMSE of the cumulative change (pp, lower is better):**

| Model | 1 day | 7 days | 30 days |
|---|---|---|---|
| SARIMA(2,0,1)(1,0,0)₇, BIC | 0.274 | 0.576 | 1.350 |
| ARIMA(3,0,3), AIC | **0.266** | 0.607 | 1.397 |
| Historical mean | 0.273 | **0.487** | **1.315** |
| Drift (last 30-day mean) | 0.275 | 0.570 | 1.809 |
| Random walk (no change) | 0.280 | 0.618 | 2.117 |
| *n forecasts* | 39 | 36 | 25 |

| 95% interval coverage (target 95%) | 1 day | 7 days | 30 days |
|---|---|---|---|
| SARIMA (BIC) | 100% | 100% | **72%** |
| SARIMA + GARCH | 94.9% | 94.4% | 48% |

- Inflation is persistent, so "no change" is the wrong benchmark: at 30 days every model with a drift beats the random walk
  by 36–38%.
- **The historical mean is the model to beat, and nothing beats it.** The 30-day windows overlap heavily, so the 25
  forecasts amount to only about 2 independent observations.
- The 30-day bands are somewhat too narrow: the drift sped up from about 1%/month in spring to about 2%/month in Sep–Oct.
- GARCH rescaling worsens coverage at every horizon, confirming the ARCH-LM result.

**Changes since the first run (5 November data, before re-coding):** prices are identical; only `sub_category_number` was
added to 6,061 CSVs. Share of products with a subclass 45% → 58%; index +11.2% → +12.3%; chosen model ARMA(2,1) →
SARIMA(2,0,1)(1,0,0)₇ (a weekly effect appears); November forecast +1.09% → +1.35%; the Migros → A101 Granger effect
disappeared; 30-day 95% coverage 32% → 72%. The main conclusions are unchanged.

---

## 7. Store-weighted index and the ASYU 2026 paper windows

*By Onur*

### 7.1 Store-weighted prototype (including non-food groups)

Code: `src/store_weighted/` (`prototype_store_weighted.py`, `decompose.py`, `weights_food.csv`, `weights_nonfood.csv`) ·
Details: `docs/store_weighted/`

**Question:** how does the two-stage, store-weighted method (Jevons within each store, then stores combined by branch count
or equally) perform on the windows of the ASYU 2026 paper (Tables III/VI)? It was run without changing the upstream loader
or `turkey_inflation.py` (12 seconds).

**Aggregate (rent excluded, as in the paper):**

| Window | TÜİK | ENAG | İTO | Paper (Carli) | Prototype, equal | Prototype, branch |
|---|---|---|---|---|---|---|
| March (03-01→04-01) | 1.94 | 4.10 | 2.97 | 2.00 | 1.20 | 1.13 |
| April (04-01→05-01) | 4.18 | 5.07 | 3.74 | 1.16 | 0.22 | −0.16 |
| May (05-01→06-01) | 1.71 | 2.16 | 1.53 | 0.62 | −0.41 | −0.79 |

**By group:**

| | Paper | Equal | Branch | Stores |
|---|---|---|---|---|
| Food, Mar | 2.22 | 1.33 | 1.26 | 9 |
| Food, Apr | 1.84 | 1.05 | 0.53 | 10 |
| Food, May | 1.26 | −0.18 | −0.74 | 3 |
| Clothing, Apr | −1.34 | −3.43 | −3.87 | 8 |
| Clothing, May | −0.42 | −0.72 | −0.79 | 3 |
| Home/Construction, Apr | 1.95 | 1.36 | 1.35 | 10 |
| Home/Construction, May | 0.42 | 0.40 | 0.42 | 4 |
| Cosmetics, May | −0.69 | −2.54 | −3.16 | 2 |

**Where the gap comes from (food):**

| Window | Carli per product (paper) | Jevons per product | Carli per store | Jevons per store |
|---|---|---|---|---|
| March | 2.22 | 1.28 | 2.02 | 1.33 |
| April | 1.84 | 0.89 | 1.79 | 1.05 |

Switching from arithmetic (Carli) to geometric (Jevons) averaging accounts for about **0.9 pp**; moving from product-level to
store-level aggregation changes little. Carli is an upward-biased formula; TÜİK uses Jevons at the elementary level.

**Caveats:**
- Every group fell below the 40% classification threshold (food 34–37%, clothing 0–13%, home 6–15%), so every headline
  number uses the group-level Jevons fallback, not subclass weights.
- Branch weights: A101 is absent in March, so Migros gets 59%. In April A101 gets 87%, because it inherits the
  BİM/Şok/Tarım Kredi/Hakmar share.
- The May window has 3 food stores; Gürmar, with 257 products, carries 60% of the weight. Cosmetics has 2 stores (84% of
  products from Dermomarket).
- 21 of 39 non-food branch counts were missing and imputed; online-only stores got the segment median.

**v2: clothing at TÜİK 4-digit groups** (gender optional, extra garment words, light stemming). The classified share rose from
8% to 93% in April and from 0.1% to 77% in May; results barely changed (April equal −3.43 → −3.47). Spot check: 23 of 24
matches correct. Clothing in April is still far below the paper (−1.34) because of weighting, not classification: in the paper
Koton is 50% of products (+0.3%), while with store weights Civil, Colins, LCW and Vakko (−6 to −8%) each count as much as Koton.

### 7.2 Imputed daily indices on the paper windows

Code: `src/forecasting/paper_windows.py` · Outputs: `reports/index/paper_windows*.csv`, `reports/paper_windows_tables.html`
(and `.pdf`) · Run of 20 November, 20 imputation draws (Section 2.5)

The paper's numbers are taken from the presentation PDF (Tables 3/6): 2.00 / 1.16 / 0.62. The upstream summary CSV has since
been regenerated and no longer matches the paper.

**Paper windows, aggregate:**

| Month | Groups compared | Weight | Paper | Our index | 90% band | TÜİK, same groups | TÜİK headline |
|---|---|---|---|---|---|---|---|
| Mar | 01 | 24.4% | 2.00 | 1.30 | 0.18 … 2.36 | 1.80 | 1.94 |
| Apr | 01, 03, 05 | 40.3% | 1.16 | 0.87 | 0.73 … 0.98 | 4.67 | 4.18 |
| May | 01, 03, 05, 13 | 44.8% | 0.62 | 0.25 | −0.47 … 0.85 | 2.13 | 1.71 |

Groups are weighted by TÜİK 2026 basket weights, renormalised over the groups compared. Housing (04) is left out, as in the
paper. Groups with no web data in a month are also left out, because their filled values come from TÜİK.

**Paper windows by group:**

| Month | Group | Observed | Imputed mean | 90% band | TÜİK | Paper |
|---|---|---|---|---|---|---|
| Mar | 01 Food | 1.42 | 1.30 | 0.18 … 2.37 | 1.80 | 2.22 |
| Apr | 01 Food | 0.10 | 0.14 | 0.01 … 0.27 | 3.70 | 1.84 |
| Apr | 03 Clothing | 2.22 | 1.99 | 1.48 … 2.65 | 8.94 | −1.34 |
| Apr | 05 Furnishings | 2.09 | 2.02 | 1.66 … 2.35 | 3.41 | 1.95 |
| May | 01 Food | 1.17 | 1.24 | −0.13 … 2.27 | −0.48 | 1.26 |
| May | 03 Clothing | −3.40 | −3.25 | −3.59 … −2.94 | 11.29 | −0.42 |
| May | 05 Furnishings | −0.07 | 0.12 | −0.15 … 0.66 | 1.99 | 0.42 |
| May | 13 Personal care | 1.73 | 1.23 | −4.64 … 2.48 | 0.51 | −0.69 |

**Reading:**
- In all three windows our index is below both the paper and TÜİK. Against the paper, much of the difference is the
  Carli/Jevons gap (7.1).
- TÜİK's large clothing rises in April and May (+8.94, +11.29; new season) are missing from the web index. This is the same
  issue as the clothing problem in 2.5: the matched-model method does not see new-season items.
- In food in April, TÜİK is 3.70 and the web 0.10–0.14, matching the finding in Section 5.6 that the web misses the April jump.

Full March–October results for all 13 groups (observed, imputed, band, TÜİK, backcast share) are in **Appendix C**.

---

## 8. External seasonality and holiday/campaign prior transfer

*By Doruk*

Source: `DISSAL_PRIOR_DENEY_RAPORU.md` (files in the `colab_pack/` folder, not in this repository). The indices of Section 6 see only 2026, so they cannot learn annual seasonality; this experiment tries to fill that gap with official 2015–2025 data.

*2015–2025 Official TÜİK COICOP → Forecasting a Short-Sample Web CPI Time Series*

- **Notebook:** `colab_pack/04_dissal_prior_ve_tatil_transferi.ipynb`
- **Generator Script:** `07_generate_external_prior_notebook.py`
- **Prior Dataset:** `colab_pack/data/tuik_coicop_2015_2025.csv` (`2015-01` – `2025-12`, 132 months, no 2026 data)
- **Figures:** `colab_pack/outputs/figures_prior/`

---

### 8.1 Executive Summary

Because our web-based high-frequency inflation index (**Fixed Store Panel: 56 national stores, 5 core COICOP groups**) covers only the period **1 March – 26 November 2026** (`Train ≤ 30 September`: **214 days**), it cannot learn annual seasonality or the campaign/holiday shocks of specific periods of the year from its own training data. In particular:
- **`indirim_gunu` (11.11 and Efsane Cuma / Black Friday)** is **entirely `0.0`** in the training (`≤ 30 September`) and validation (`October`) windows (`0` positive observations).
- **November, December, January and February** do not appear in the training set at all.
- Religious holidays (`bayram`) are observed only twice (9 days) in the training set.

In this experiment, regime-independent seasonal/campaign prior coefficients were learned **without data leakage**, using only the **`2015–2025` (11 full years, 132 months)** official TÜİK COICOP series and the Diyanet Hijri holiday calendar; these coefficients were transferred to the short Web CPI series using **4 different transfer methods** (Bayesian Ridge MAP, SARIMA+Offset, Multiplicative Prior and Prior-Residual PyTorch Deep Learning).

**Main Results:**
1. **Daily Locked November Test (`1–26 November 2026`):** In **all 5 of the 5 model families** — `Drift`, `SARIMA`, `Ridge/MAP`, `PyTorch GRU` and `PyTorch TCN_1D` — the mean rolling RMSE (`h = 1, 7, 14` days) decreased by **between `4.7%` and `9.4%`**.
2. **Best Daily Score Across the Project:** `Drift + TÜİK Prior` (`RMSE_ort = 0.1806`, `-9.1%`) and `Bayesian Ridge MAP` (`0.1849`, `-8.2%`) outperformed all previous baseline models in the project (`Lasso_ARX: 0.1942`, `SARIMA: 0.1980`, `Drift: 0.1986`).
3. **Fully Blind November Forecast (`31 October` cut-off, no November data):**
   - For the realised Web November (`0.53%`), `Drift + TÜİK Prior` forecast **`0.54%`** and `SARIMA + Prior Offset` forecast **`0.52%`**.
   - For the official TÜİK November (`1.11%`), `TCN_1D + Prior` (`idx_panel_tuik`) and `Drift / SARIMA + Prior` (`idx_panel_esit`) forecast **`1.13%`** (`+0.02 pp` error).
4. **Domain Alignment Finding at Weekly Frequency:** Because `03 Clothing` is excluded from the fixed panel, the raw `CP00` October multiplier (`1.60x`), which contains the clothing-driven October jump (`+11.71%`), distorted the weekly forecast; when only the panel-aligned campaign prior was used, the weekly `RMSE_ort` improved for both `idx_panel_tuik` (`0.3814` → **`0.3697`**) and `idx_panel_esit` (`0.5986` → **`0.5698`**).
5. **December 2026 & January 2027 Forward Forecast:** While the prior-free `SARIMA` gave a flat forecast of `1.86%` for January 2027, the TÜİK prior-supported models captured the year-end slowdown in December 2026 (**`1.11% – 1.17%`**) and the minimum wage/administered price jump in January 2027 (**`2.87% – 3.06%`**).

---

### 8.2 Data Sources and Leakage-Free Experimental Setup

| Component | Coverage / Date Range | Role |
|---|---|---|
| **Daily Web Panel** (`panel_daily_dataset.csv`) | `2026-03-01` – `2026-11-26` (271 days) | Target series (`idx_panel_tuik`, `idx_panel_esit`) and daily exogenous variables |
| **Weekly Web Panel** (`panel_weekly_dataset.csv`) | `2026-03-08` – `2026-11-22` (38 full weeks) | Weekly (`W-SUN`) holdout test (`4 October – 22 November`, 8 weeks) |
| **External Prior Data** (`tuik_coicop_2015_2025.csv`) | `2015-01` – `2025-12` (132 months, 13 COICOP) | Estimation of seasonal multipliers ($S_m$) and Hijri holiday coefficients with **no 2026 data** |
| **Time Split (Daily)** | `Train ≤ 2026-09-30` \| `Val: October` \| `Test: 1–26 November` | In the blind November test, all models and the bridge equation see data up to `31 October` at the latest |

#### 8.2.1 2015–2025 Official TÜİK Seasonal Multipliers ($S_m$, Huber M-Estimator)

To bring years in which the inflation level ranged between `10%` and `65%` onto a common scale and to suppress the effect of exchange-rate shocks such as December 2021, each month's inflation was divided by the 12-month trimmed regime trend ($r_{y,m} = \pi_{y,m} / \mu_{y,m}$) and estimated with **Huber `RLM`** together with the Diyanet Hijri holiday share (`mean = 1.000`):

| Month | Headline TÜİK (`CP00`) | 5-Group Panel (`PANEL5_TUIK`) | Equal Weight (`PANEL5_ESIT`) | Food (`CP01`) | Household Goods (`CP05`) | Technology (`CP08`) | Personal Care (`CP12`) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **1 (January)** | **1.746** | **2.339** | **2.124** | 2.694 | 2.009 | 1.313 | **2.739** |
| **2 (February)** | 0.751 | 1.158 | 0.943 | 1.650 | 0.460 | 1.055 | 0.827 |
| **3 (March)** | 0.917 | 1.081 | 0.875 | 1.517 | 0.770 | 0.546 | 0.814 |
| **4 (April)** | 1.318 | 1.018 | 0.978 | 1.189 | 1.196 | 0.165 | 1.127 |
| **5 (May)** | 0.807 | -0.068 | 0.264 | -0.490 | 0.514 | 0.862 | 0.806 |
| **6 (June)** | **0.717** | 0.361 | 0.719 | -0.111 | 0.881 | 1.165 | 0.871 |
| **7 (July)** | 0.897 | 0.831 | 1.038 | 0.243 | 1.069 | 1.590 | 0.728 |
| **8 (August)** | 0.757 | 0.667 | 0.896 | 0.140 | 0.761 | 1.208 | 1.032 |
| **9 (September)** | 1.013 | 0.883 | 1.017 | 0.549 | 1.085 | 1.009 | 1.172 |
| **10 (October)** | **1.599** | 1.568 | 1.351 | 1.898 | 1.328 | 1.192 | 0.741 |
| **11 (November)** | **0.784** | 0.857 | 0.801 | 0.902 | **0.753** | 1.035 | **0.641** |
| **12 (December)** | **0.694** | 1.305 | 0.995 | 1.820 | 1.174 | 0.860 | **0.503** |

#### 8.2.2 Distribution to the Daily Calendar ($s_t$)
Preserving the monthly mean constraint ($\frac{1}{N_m}\sum_{t \in m} s_t = S_m$):
- **November (`S_11 = 0.784x`):** While the 18 normal November days remain at the `1.00x` base rate, the entire monthly slowdown of `21.6%` was concentrated on the 12 campaign days (`9–12 November` 11.11 and `23–30 November` Efsane Cuma):
  $$s_{\text{indirim}} = \frac{30 \cdot 0.784 - 18 \cdot 1.00}{12} = 0.460\text{x} \quad (\text{a } -54\% \text{ brake on the daily growth rate})$$
- **Religious Holiday & Eve Week:** Holiday days (`0.10x`) and the 7 days before the holiday (`0.25x`) were defined as an online price-update pause/campaign and normalised to the monthly mean $S_m$.

*Figure (2015–2025 TÜİK Seasonal Multipliers and Daily Prior Profile):* `colab_pack/outputs/figures_prior/01_tuik_2015_2025_prior_profile.png`

---

### 8.3 The 4 Prior Transfer Methods Applied

1. **Method A — Prior-Centered Bayesian Ridge (`MAP`):**
   $$\hat{w}_{\text{MAP}} = \arg\min_w \|y - Xw\|_2^2 + (w - w_0)^\top \Lambda (w - w_0) = (X^\top X + \Lambda)^{-1}(X^\top y + \Lambda w_0)$$
   - For `indirim_gunu`, which is never observed in training, the corresponding column of $X^\top X$ is `0`, so standard Ridge leaves the coefficient at `0`, whereas the MAP formula automatically pulls the coefficient **`100%` to the external prior $w_0$** (`-0.0173%/day` and `-0.0205%/day`).
   - For `pazartesi`, which is abundantly observed in training, the model learns its own effect from the data (`+0.056%/day`) even though $w_0 = 0$.
2. **Method B — External Calendar Pressure Offset (`SARIMA + Prior Offset`):**
   - The cumulative external prior path $P_t$ is subtracted from the log index; without spending extra degrees of freedom (`df = 0`), `SARIMA` is trained only on the residual $y_t - P_t$, and $P_{t+h}$ is added back over the forecast horizon.
3. **Method C — Multiplicative Seasonal & Campaign Factor (`Drift / ETS + TÜİK Prior`):**
   - The seasonally adjusted base daily rate $\hat{b}$ is scaled by the multipliers $s_{t+h}$ of future calendar days.
4. **Method D — Prior-Residual Deep Learning (`PyTorch GRU & TCN_1D`, 3-Seed Ensemble: `42, 123, 777`):**
   - It was found that in standard DL models the `indirim_gunu` column, which remains `0` throughout training, creates dead gradients (`grad = 0`) and random initial-weight noise. In the Prior-Residual architecture, the network learns only the macro (`USD/TRY`, `Motorin`, `Brent`, `pct_moved`, `Pazartesi`) and autoregressive deviations around the external TÜİK prior path.

---

### 8.4 Daily Experiment Results (Locked November Test: `1–26 November 2026`)

Source: `colab_pack/outputs/external_prior_ablation_daily_scores.csv`

#### 8.4.1 `idx_panel_tuik` (Actual Web November: **`0.53%`** | Actual Official TÜİK November: **`1.11%`**)

| Family | Model | `RMSE_h1` | `RMSE_h7` | `RMSE_h14` | **`RMSE_ort`** | `DM_p (h=1)` | Blind Web Nov (`%`) | Blind TÜİK Nov (`%`) | `|TÜİK Error|` (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C: Multiplicative | Drift (Base) | 0.1339 | 0.3267 | 0.1350 | 0.1986 | — | 0.61 | 1.14 | 0.03 |
| C: Multiplicative | **Drift + TÜİK Prior (C)** | **0.1319** | **0.3036** | **0.1064** | **0.1806** | 0.3486 | **0.54** | 1.00 | 0.11 |
| C: Multiplicative | ETS (Base) | 0.1332 | 0.3039 | 0.1916 | 0.2096 | 0.8328 | 0.34 | 0.58 | 0.53 |
| C: Multiplicative | ETS + TÜİK Prior (C) | 0.1318 | 0.2929 | 0.2503 | 0.2250 | 0.6788 | 0.28 | 0.44 | 0.67 |
| B: Offset | SARIMA (Base) | 0.1349 | 0.3304 | 0.1288 | 0.1980 | 0.8269 | 0.58 | 1.09 | 0.02 |
| B: Offset | **SARIMA + Prior Offset (B)** | **0.1332** | **0.3138** | **0.1190** | **0.1886** | 0.8972 | **0.52** | 0.96 | 0.15 |
| A: Bayes MAP | Ridge ARX (Zero Prior) | 0.1380 | 0.3291 | 0.1372 | 0.2015 | 0.4628 | 0.63 | 1.19 | 0.08 |
| A: Bayes MAP | **Bayesian Ridge MAP (A)** | **0.1362** | **0.3029** | **0.1157** | **0.1849** | 0.6961 | **0.48** | 0.88 | 0.23 |
| D: PyTorch DL | GRU PyTorch (Base) | 0.1374 | 0.3633 | 0.1794 | 0.2267 | 0.6940 | 0.70 | 1.35 | 0.24 |
| D: PyTorch DL | **GRU + Prior Residual (D)** | 0.1442 | **0.3406** | **0.1512** | **0.2120** | 0.1825 | **0.62** | **1.18** | **0.07** |
| D: PyTorch DL | TCN_1D PyTorch (Base) | 0.1395 | 0.3557 | 0.2034 | 0.2329 | 0.3433 | 0.66 | 1.25 | 0.14 |
| D: PyTorch DL | **TCN_1D + Prior Residual (D)** | **0.1305** | **0.3154** | **0.1873** | **0.2111** | 0.5604 | **0.60** | **1.13** | **0.02** |

#### 8.4.2 `idx_panel_esit` (Actual Web November: **`0.06%`** | Actual Official TÜİK November: **`1.11%`**)

| Family | Model | `RMSE_h1` | `RMSE_h7` | `RMSE_h14` | **`RMSE_ort`** | Blind Web Nov (`%`) | Blind TÜİK Nov (`%`) | `|TÜİK Error|` (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| C: Multiplicative | Drift (Base) | 0.2201 | 0.5846 | 0.3726 | 0.3924 | 0.68 | 1.25 | 0.14 |
| C: Multiplicative | **Drift + TÜİK Prior (C)** | **0.2169** | **0.5617** | **0.3229** | **0.3672** | 0.60 | **1.13** | **0.02** |
| C: Multiplicative | ETS (Base) | 0.2172 | 0.5334 | 0.2704 | 0.3404 | 0.37 | 0.80 | 0.31 |
| C: Multiplicative | ETS + TÜİK Prior (C) | 0.2143 | 0.5230 | 0.3058 | 0.3477 | 0.29 | 0.69 | 0.42 |
| B: Offset | SARIMA (Base) | 0.2211 | 0.5848 | 0.3661 | 0.3907 | 0.68 | 1.24 | 0.13 |
| B: Offset | **SARIMA + Prior Offset (B)** | **0.2182** | **0.5666** | **0.3253** | **0.3700** | 0.60 | **1.13** | **0.02** |
| A: Bayes MAP | Ridge ARX (Zero Prior) | 0.2253 | 0.5795 | 0.3362 | 0.3803 | 0.63 | 1.18 | 0.07 |
| A: Bayes MAP | **Bayesian Ridge MAP (A)** | **0.2219** | **0.5468** | **0.2726** | **0.3471** | **0.46** | 0.94 | 0.17 |
| D: PyTorch DL | GRU PyTorch (Base) | 0.2212 | 0.5885 | 0.3844 | 0.3981 | 0.75 | 1.35 | 0.24 |
| D: PyTorch DL | **GRU + Prior Residual (D)** | 0.2328 | **0.5815** | **0.3202** | **0.3782** | **0.56** | **1.07** | **0.04** |
| D: PyTorch DL | TCN_1D PyTorch (Base) | 0.2180 | 0.6216 | 0.3980 | 0.4126 | 0.52 | 1.03 | 0.08 |
| D: PyTorch DL | **TCN_1D + Prior Residual (D)** | **0.2115** | **0.5839** | 0.4023 | **0.3992** | 0.67 | 1.23 | 0.12 |

*Figure (Locked November Ablation and Blind November Paths Starting 31 October):* `colab_pack/outputs/figures_prior/02_nov_ablation_and_blind_paths.png`

---

### 8.5 Weekly Experiment Results (`4 October – 22 November 2026`, 8 Full Weeks) and Domain Alignment

Source: `colab_pack/outputs/external_prior_ablation_weekly_scores.csv`

Because the weekly holdout window covers the whole of October, an important **domain alignment** finding emerged:
- The official headline TÜİK (`CP00`) October multiplier (`1.60x`) stems mainly from the winter-season transition in the **`03 Clothing and Footwear`** group (`2015–2025` October median `+11.71%`).
- Because `03 Clothing` is excluded from our Fixed Store Panel, applying the raw `CP00` October multiplier to the panel produced an upward bias in the October weeks (`0.3814` → `0.6386`).
- When the clothing distortion was left out and only the panel-aligned **E-Commerce Campaign Prior (`s_indirim = 0.460x`)** was transferred, improvement was obtained across all horizons:

| Basket | Model | `RMSE_h1` (1 Week) | `RMSE_h2` (2 Weeks) | `RMSE_h4` (4 Weeks) | **`RMSE_ort`** |
|---|---|---:|---:|---:|---:|
| `idx_panel_tuik` | Weekly Drift (Base) | 0.2354 | 0.3533 | 0.5554 | 0.3814 |
| `idx_panel_tuik` | *Weekly Drift + Raw CP00 Prior (03 Clothing included)* | *0.3000* | *0.5563* | *1.0594* | *0.6386* |
| `idx_panel_tuik` | **Weekly Drift + Campaign Prior (Aligned)** | **0.2235** | **0.3439** | **0.5418** | **0.3697** |
| `idx_panel_tuik` | Weekly SARIMA (Base) | 0.2344 | 0.3517 | 0.5406 | 0.3756 |
| `idx_panel_tuik` | **Weekly SARIMA + Campaign Offset (Aligned)** | **0.2211** | **0.3454** | 0.5493 | **0.3719** |
| `idx_panel_esit` | Weekly Drift (Base) | 0.3187 | 0.5309 | 1.0227 | 0.6241 |
| `idx_panel_esit` | **Weekly Drift + Campaign Prior (Aligned)** | **0.2999** | **0.5066** | **0.9879** | **0.5981** |
| `idx_panel_esit` | Weekly SARIMA (Base) | 0.3070 | 0.5022 | 0.9865 | 0.5986 |
| `idx_panel_esit` | **Weekly SARIMA + Campaign Offset (Aligned)** | **0.2849** | **0.4679** | **0.9564** | **0.5698** |

---

### 8.6 December 2026 and January 2027 Forward Forecasts

Source: `colab_pack/outputs/dec2026_jan2027_prior_forecasts.csv`

A 66-day-ahead forecast was produced using all data (`≤ 26 November 2026`) and the bridge equation updated with the official November TÜİK figure (`1.11%`):

| Basket | Model | Month | Web Forecast (`%`) | **Official TÜİK Forecast (`%`)** | 90% Confidence Band (`%`) |
|---|---|---|---:|---:|---:|
| `idx_panel_tuik` | Base SARIMA (No Prior) | `2026-12` | 0.65 | 1.26 | `[0.10, 2.42]` |
| `idx_panel_tuik` | **SARIMA + TÜİK Prior (B)** | `2026-12` | 0.46 | **1.11** | `[0.16, 2.06]` |
| `idx_panel_tuik` | **Bayesian Ridge MAP (A)** | `2026-12` | 0.50 | **1.17** | `[0.23, 2.11]` |
| `idx_panel_tuik` | Base SARIMA (No Prior) | `2027-01` | 0.94 | 1.86 | `[0.75, 2.98]` |
| `idx_panel_tuik` | **SARIMA + TÜİK Prior (B)** | `2027-01` | 1.21 | **2.87** | `[1.73, 4.02]` |
| `idx_panel_tuik` | **Bayesian Ridge MAP (A)** | `2027-01` | 1.34 | **3.06** | `[1.96, 4.16]` |
| `idx_panel_esit` | Base SARIMA (No Prior) | `2026-12` | 0.58 | 1.34 | `[-0.05, 2.74]` |
| `idx_panel_esit` | **SARIMA + TÜİK Prior (B)** | `2026-12` | 0.37 | **1.06** | `[0.03, 2.10]` |
| `idx_panel_esit` | **Bayesian Ridge MAP (A)** | `2026-12` | 0.30 | **1.01** | `[-0.04, 2.05]` |
| `idx_panel_esit` | Base SARIMA (No Prior) | `2027-01` | 1.04 | 1.88 | `[0.54, 3.22]` |
| `idx_panel_esit` | **SARIMA + TÜİK Prior (B)** | `2027-01` | 1.33 | **3.02** | `[1.81, 4.23]` |
| `idx_panel_esit` | **Bayesian Ridge MAP (A)** | `2027-01` | 1.31 | **3.01** | `[1.80, 4.22]` |

*Figure (December 2026 – January 2027 Forward Forecast Trajectory and Comparison with Official TÜİK):* `colab_pack/outputs/figures_prior/03_dec2026_jan2027_forecasts.png`

---

### 8.7 Methodological Limitations and Conclusion

1. **Statistical Significance and Horizon Effect:** Because the locked November test is 26 days long, the 1-step (`h=1`) Diebold-Mariano `p` values remain above `0.05` (`0.13–0.56`); the main strength of the external prior appears at the **7- and 14-day horizons**, where the campaign/seasonality effect accumulates (reductions of up to `-21.2%` in `RMSE_h14`).
2. **Damped ETS Interaction:** Because damped-trend `ETS` models already bend the slope downward, adding the November brake on top of them led to an excessive downward correction; for this reason, external prior transfer works much better with the `Drift`, `SARIMA`, `Bayesian Ridge MAP` and `Prior-Residual PyTorch DL` families.
3. **Domain Alignment:** When transferring seasonality from external macro series, exact alignment with the category coverage of the target panel (e.g. the exclusion of `03 Clothing`) is critical.

Overall, in short-sample high-frequency inflation forecasting, **leakage-free prior transfer from 2015–2025 official TÜİK data** systematically reduced forecast error across all main model families and also allowed the models to capture year-end/year-start seasonal breaks never seen in the training set (Efsane November, the December brake, the January jump).

---

## 9. Daily basket index: comparison of AutoARIMA and persistence

*By Kenan · Source: `rapor_auto_arima.md` (the data file `basket_index_daily.csv` and the figures are not in this repository)*

Section 4 forecasts individual products, and Section 6 forecasts only the food index. This study forecasts the **daily
basket index covering all 13 groups** and the group indices.

**Data:** `basket_index_daily.csv`, 20 February – 19 November 2026 (273 days). **Test:** last 30 days (21 October – 19 November), rolling
window, with the model refitted every day; 1- and 7-day-ahead forecasts.

### 9.1 Summary

- At 1 day ahead, no model beats persistence (the last value) by a significant margin.
- AutoARIMA's small gain comes from the trend; a drift model gives the same result. Weekly seasonality (m = 7) does not
  contribute.
- At 7 days ahead, AutoARIMA and drift reduce the error by 20–30%, but this is not significant in the 30-day test (DM p ≈ 0.12–0.23).
- Forecasting the 13 subgroups separately and combining them with the TÜİK 2026 weights (bottom-up) gave the lowest error (RMSE 3.56,
  persistence 3.70). The difference is not significant (p = 0.17).

### 9.2 Data

- `index_full`: index computed with all products that have a price on that day. Coverage is 52% in March and 100% in November.
- `index_fixed`: index computed with the fixed set of products tracked from the start. In practice it consists of 4 groups (food, clothing,
  housing, furnishings).
- `group_01 … group_13`: COICOP 2018 main expenditure groups.

There are no missing values at the index level; therefore, a comparison of leaving NaNs versus linear imputation could not be carried out with these data.

**Irregularities in the data (not cleaned):**

- 11 March: sudden drop in clothing
- June–August: index almost flat (scraping gap; Section 2.5)
- August–September: +27% / −15% in restaurants
- 2 November: +49% in information & communication
- 24–27 October: sharp rise in the index (start of the test period)
- G02, G10, G12: step series that change 5–8 times over 273 days

### 9.3 Method

- **Models:** persistence, drift (last value + mean daily change), AutoARIMA (pmdarima, stepwise selection by AIC),
  AutoSARIMA (m = 7), model averages and bottom-up.
- **Bottom-up:** the 13 groups were forecast separately and aggregated with weights. Because ARIMA failed in G02, G10 and G12,
  persistence was used for these groups.
- **Weights:** TÜİK 2026 CPI weights and, for comparison, weights estimated from the data (NNLS on the previous 20 days).
- **Metrics:** MAPE, sMAPE, RMSE and R² relative to persistence = 1 − SSE_model / SSE_persistence.
- **Significance:** Diebold–Mariano test against persistence.

### 9.4 Results

**Total index**

| Series | Horizon | Model | MAPE % | RMSE | R² | DM p |
|---|---|---|---|---|---|---|
| Fixed basket | 1 day | Persistence | 0.203 | 3.08 | 0 | – |
| | | Drift | 0.197 | 2.97 | 0.069 | 0.15 |
| | | AutoARIMA | 0.198 | 3.04 | 0.025 | 0.77 |
| | | AutoSARIMA (m=7) | 0.201 | 3.11 | −0.016 | – |
| | 7 days | Persistence | 0.809 | 12.77 | 0 | – |
| | | Drift | 0.743 | 11.38 | 0.207 | 0.22 |
| | | AutoARIMA | 0.744 | 11.33 | 0.213 | 0.23 |
| Full basket | 1 day | Persistence | 0.168 | 3.70 | 0 | – |
| | | Drift | 0.163 | 3.62 | 0.048 | 0.28 |
| | | AutoARIMA | 0.169 | 3.63 | 0.039 | 0.62 |
| | | AutoSARIMA (m=7) | 0.169 | 3.63 | 0.039 | – |
| | 7 days | Persistence | 0.731 | 10.77 | 0 | – |
| | | Drift | 0.662 | 8.99 | 0.302 | 0.12 |
| | | AutoARIMA | 0.665 | 9.01 | 0.299 | 0.14 |

**By group (1 day)**

| Group | Persistence RMSE | AutoARIMA RMSE | Drift RMSE | AutoARIMA R² | Drift R² |
|---|---|---|---|---|---|
| G01 Food | 5.25 | 5.24 | 5.15 | 0.002 | 0.037 |
| G02 Alcohol & tobacco* | 0.88 | 547.7 | 0.88 | failed | 0.001 |
| G03 Clothing | 4.12 | 4.09 | 4.09 | 0.014 | 0.015 |
| G04 Housing | 8.65 | 9.31 | 8.39 | −0.160 | 0.057 |
| G05 Furnishings | 4.23 | 4.23 | 4.29 | 0.000 | −0.028 |
| G06 Health | 0.97 | 1.76 | 0.96 | −2.305 | 0.005 |
| G07 Transport | 0.95 | 1.14 | 0.96 | −0.429 | −0.027 |
| G08 Information & communication | 106.2 | 112.3 | 106.3 | −0.119 | −0.001 |
| G09 Recreation & culture | 4.49 | 4.52 | 4.50 | −0.015 | −0.005 |
| G10 Education* | 2.86 | 11.95 | 2.93 | −16.4 | −0.046 |
| G11 Restaurants & accommodation | 0.35 | 0.35 | 0.39 | −0.029 | −0.238 |
| G12 Insurance & financial services* | 0.50 | 707.2 | 0.50 | failed | 0.005 |
| G13 Personal care | 6.12 | 6.49 | 6.09 | −0.125 | 0.009 |

\* Step series. AutoARIMA is worse than persistence in 11 of the 13 groups. G08's high error stems from the
2 November jump.

**Bottom-up (full basket, 1 day)**

| Model | Weights | RMSE | R² | DM p |
|---|---|---|---|---|
| Persistence | – | 3.70 | 0 | – |
| AutoARIMA (direct) | – | 3.63 | 0.039 | 0.62 |
| Drift + AutoARIMA average (direct) | – | 3.61 | 0.050 | 0.39 |
| Bottom-up AutoARIMA (ARIMA also in step groups) | estimated | 16.15 | −18.0 | 0.09 |
| Bottom-up AutoARIMA | estimated | 3.56 | 0.075 | 0.38 |
| Bottom-up AutoARIMA | TÜİK 2026 | 3.58 | 0.067 | 0.43 |
| Bottom-up Drift | TÜİK 2026 | 3.64 | 0.033 | 0.26 |
| Bottom-up Drift + AutoARIMA | TÜİK 2026 | 3.56 | 0.075 | 0.17 |

Official and estimated weights give almost the same result. The correlation between the daily changes of `index_full` and the changes of the
TÜİK-weighted group index over the last 30 days is 0.998.

**TÜİK 2026 weights (%):** Food 24.44, Alcohol & tobacco 2.75, Clothing 7.90, Housing 11.40, Furnishings 7.92, Health 2.79,
Transport 16.62, Information & communication 3.10, Recreation & culture 4.34, Education 2.02, Restaurants & accommodation 11.13, Insurance & financial services 1.07,
Personal care 4.49. Source: news reports by [BloombergHT](https://www.bloomberght.com/tuik-enflasyon-sepetini-guncelledi-3768108)
and [Ekonomim](https://www.ekonomim.com/ekonomi/enflasyon-sepetinde-agirliklar-degisti-gida-dustu-ulastirma-artti-haberi-873177) relaying the TÜİK announcement.

*The figures (`fig1_index_forecast.png`, `fig2_groups_r2.png`, `fig3_rmse_comparison.png`) are in Kenan's working folder.*

**Connection:** Same result as Section 4 (product level) and Section 6 (food index): at short horizons, persistence / the historical
mean cannot be beaten; models that carry drift move ahead only at longer horizons (7–30 days).

---

## 10. Literature review

*By Arhan*

### 10.1 Why persistence is hard to beat

Inflation (and individual prices) is strongly persistent: today's value is the best simple forecast of tomorrow's.
Prices are "sticky"; they stay unchanged for months and then jump in steps. For a model to beat persistence, it
must know in advance **when and by how much the jump will occur**. Linear models that see only past prices (the
ARIMA family) cannot know this; on the quiet days in between they also forecast small, unnecessary movements and add
error. Our Section 4 result is exactly this.

### 10.2 Atkeson and Ohanian (2001): the AO benchmark

- **What:** "Next year's inflation = average inflation over the last four quarters." No model building, no parameter
  estimation.
- **Finding:** In the US in 1984–1999, Phillips curve models could not beat this simple forecast.
- **Impact:** Most subsequent studies test new models against AO (or a pure random walk).
- **Difference from persistence:** persistence = last observation; AO = average of the last 4 observations. Both
  follow the logic of "carry the past forward".

### 10.3 Stock and Watson (2007)

- "Why Has U.S. Inflation Become Harder to Forecast?"
- Since 1985, almost no multivariate model has consistently beaten the best univariate model (UC-SV: unobserved
  component + stochastic volatility). They are good in some periods and bad in others.
- Their proposed UC-SV model splits inflation into a permanent (random walk) and a transitory component; the
  variances of the two components change over time. It became a standard benchmark in later studies (including the RBA).

### 10.4 Reserve Bank of Australia (RBA)

**RDP 2003-12, "The Real-Time Forecasting Performance of Phillips Curves":** With real-time data, Phillips curve
models could not beat naive and autoregressive benchmarks in most sub-periods. The authors find the performance
disappointing.

**RDP 2009-06, "Inflation Volatility and Forecast Accuracy" (Hall and Jääskelä):**
- Method: UC-SV and modified UC-SV (M-UC-SV), 10-year rolling training window, **8 quarters ahead** forecast,
  RMSE, sample split into 1977–1992 and 1993–2008.
- Benchmark: AO (forecast 8 quarters ahead = average of the last 4 quarters); chosen "because it is hard to beat".

| Country / period | AO | UC-SV | M-UC-SV | Winner |
|---|---|---|---|---|
| Australia 1977–1992 | 4.23 | **3.77** | 4.05 | Models |
| Australia 1993–2008 | **1.67** | 1.81 | 2.10 | **AO** |

- In 1993–2008, both models beat AO in Austria, Canada, Germany, Japan, the UK and the US; in France only UC-SV
  does. In Sweden and New Zealand AO wins or it is a tie.
- In 1977–1992, both models beat it in Japan; only M-UC-SV in Austria, Germany, New Zealand and the UK, only UC-SV
  in France and Sweden; neither in Canada and the US.
- The paper's summary: taken together, the two models beat AO in most countries in both periods; in the recent
  period AO is clearly superior in only one of the ten countries (Australia).
- The Canada and Sweden figures were extracted automatically from the table; they should be verified against the PDF.

**RDP 2010-03, "Modelling Inflation in Australia":** Classical expectations-augmented Phillips curve and mark-up
models do better than the new Keynesian Phillips curve. Disaggregated models give roughly the same results as
aggregate models; there is no clear gain.

**RBA Bulletin 2019, "Explaining Low Inflation Using Models":** Phillips curve and mark-up models are used to explain
trimmed mean inflation; staff have disaggregated models. No systematic comparison against persistence is reported.

**Conclusion:** In the RBA's own studies, the simple benchmark for Australia has not been beaten in the recent
period. One cannot say "the RBA beat persistence"; the correct statement is: "some newer models beat it in some
countries and periods, but not in Australia's recent period."

### 10.5 Machine learning: Medeiros, Vasconcelos, Veiga and Zilberman (2021)

- "Forecasting Inflation in a Data-Rich Environment: The Benefits of Machine Learning Methods", *Journal of
  Business & Economic Statistics* 39(1).
- US monthly inflation, 1–12 month horizon; benchmarks are random walk, AR and UC-SV; factor models and 16 ML
  methods; a large number of macro variables.
- **Random forest beats all models**; ML models beat the univariate benchmarks especially in 2001–2015.
- Lesson for us: beating the benchmark becomes possible with **a large amount of external information** (macro
  variables) and non-linear models, not with the series' own history alone.

### 10.6 Inflation forecasting with online price data

**Cavallo and Rigobon (2016), "The Billion Prices Project", *Journal of Economic Perspectives*:** The foundational
study showing that online prices can closely track the official CPI and can provide an alternative measure in
countries where official data are unreliable.

**Aparicio and Bertolotto (2020), "Forecasting Inflation with Online Prices", *International Journal of
Forecasting* 36(2):**
- Online price indices in multiple countries.
- Online indices anticipate trend changes in official inflation more than one month in advance.
- A 1-month-ahead forecast using the online index beats Bloomberg forecaster surveys.
- Target: **monthly headline inflation**; the online index is an input.

**Macias, Stelmasiak and Szafranek (2023), "Nowcasting Food Inflation with a Massive Amount of Online Prices",
*International Journal of Forecasting* 39(2):**
- Poland, food and non-alcoholic beverage prices from large online supermarkets (since 2009), real-time experiment.
- Even raw online price changes help nowcast food inflation; adding online prices to a simple, recursively
  optimised model improves accuracy.
- After COVID-19, forecasts with online prices improve relative to other approaches and stay close to forecasts made
  with expert judgement. The working paper version (NBP WP 302) states that it does better than benchmark models
  that do not use online information.
- The study closest to our project: same category (food), same data type (supermarket prices from the web), target
  **monthly food inflation**.

**Powell, Nason, Elliott et al. (2018), "Tracking and Modelling Prices Using Web-Scraped Price Microdata:
Towards Automated Daily Consumer Price Index Forecasting", *JRSS Series A* 181(3):** A study carried out with the UK
statistics office (ONS); it aims at daily CPI tracking and forecasting from product-level daily prices collected
from the web. The study closest to product-level daily price modelling; I have not read its detailed results.

**Cavallo (2018), "Scraped Data and Sticky Prices", NBER w21490:** Daily online prices in five countries. The
probability of a price change rises 40–90 days after the last change; competing products change on the same day.
Timing is modelled not by the calendar but by product-level duration and synchronisation (relevant to Section 3).

### 10.7 Disaggregated forecasting

- **RBA RDP 2010-03:** disaggregated models are roughly the same as aggregate models.
- **Cleveland Fed WP 15-19r:** modelling subcomponents separately (goods univariate, services with a state-space
  model with unemployment) significantly improves headline inflation forecasts, both point and density.
- **Cleveland Fed WP 23-34:** forecasting headline inflation directly is best; aggregating subcomponents does not
  provide a consistent benefit.
- **The evidence is mixed.** Aggregating from disaggregated items does not by itself bring a gain.

### 10.8 Comparison table

| Study | Country | Data | Target | Horizon | Benchmark | Benchmark beaten? |
|---|---|---|---|---|---|---|
| Atkeson-Ohanian 2001 | US | Macro | Headline inflation | 4 quarters | AO (their own) | Phillips curves did not beat it |
| Stock-Watson 2007 | US | Macro | Headline inflation | Quarterly | Univariate (UC-SV) | Most models did not beat it consistently |
| RBA RDP 2003-12 | Australia | Macro, real-time | Headline inflation | Quarterly | Naive, AR | No, in most sub-periods |
| RBA RDP 2009-06 | 10 countries | Macro | Headline inflation | 8 quarters | AO | Yes in most countries; **no in Australia 1993–2008** |
| Medeiros et al. 2021 | US | Many macro variables | Monthly inflation | 1–12 months | RW, AR, UC-SV | Yes (random forest) |
| Aparicio-Bertolotto 2020 | Multiple countries | Online price index | Monthly inflation | 1 month | Bloomberg survey | Yes |
| Macias et al. 2023 | Poland | Online food prices | Monthly food inflation | Nowcast | Models without online information | Yes |
| **This study (Section 4)** | Türkiye | Online supermarket prices | **Product price, daily** | 1 day | Persistence | **No** |
| **This study (Section 6)** | Türkiye | Online supermarket prices | Daily food index | 1–30 days | Historical mean | **No** (beats RW by 36% at 30 days) |
| **This study (Section 8)** | Türkiye | Online panel + 2015–2025 TÜİK prior | Daily panel index | 1–14 days | Same model without prior | Yes, in all 5 families (4.7–9.4%) |
| **This study (Section 9)** | Türkiye | Online prices, 13-group basket index | Daily basket index | 1 and 7 days | Persistence | **No** (not significant; 20–30% lower error at 7 days, p ≈ 0.12–0.23) |
| **This study (Section 5)** | Türkiye | Online supermarket prices | Subclass monthly inflation (no model) | Same month | Inflation = 0 | Only by ~8% with forward fill |

### 10.9 Implications for our study

1. **Failing to beat persistence is normal.** It is hard even for headline inflation; it is even harder for
   product-level daily prices (step-shaped series that do not change at all on most days). I did not find any study
   in the literature that beats persistence in product-level daily price forecasting.
2. **Successful online price studies define the target differently.** Aparicio-Bertolotto and Macias et al. forecast
   **monthly (food) inflation**, not product prices; the online price index is an input to the model. Switching our
   target to subclass monthly inflation is likewise consistent with the literature (Section 5).
3. **Success comes from external information.** Medeiros et al. use many macro variables, and the online price
   studies use the online index. Our baseline deliberately saw only the price history; the next step is to add
   external information (a calendar of price change days, the exchange rate, food CPI, competing supermarkets' prices).
4. **Fresh products should be treated separately.** Both in TÜİK and in the literature they are the most volatile and
   hardest-to-forecast items; the web data also track them worst (Section 5.7).
5. **The benchmark must be clear.** In the literature the benchmark (RW, AO, AR, UC-SV, survey) differs in every
   study. We use persistence at the product level, and "inflation = 0" and "last month's official change" at the
   subclass level.

### 10.10 References

- Atkeson, A. and Ohanian, L. (2001). Are Phillips Curves Useful for Forecasting Inflation? *FRB Minneapolis
  Quarterly Review* 25(1). Summary: [Stock & Watson review note](https://scholar.harvard.edu/sites/scholar.harvard.edu/files/stock/files/forecastinginflation.pdf)
- Stock, J. and Watson, M. (2007). Why Has U.S. Inflation Become Harder to Forecast? *JMCB* 39(s1). [NBER w14322 (related study)](https://www.nber.org/papers/w14322.pdf)
- RBA RDP 2003-12: [The Real-Time Forecasting Performance of Phillips Curves](https://www.rba.gov.au/publications/rdp/2003/pdf/rdp2003-12.pdf)
- RBA RDP 2009-06: [Inflation Volatility and Forecast Accuracy, section 4](https://www.rba.gov.au/publications/rdp/2009/2009-06/for-inflation.html), [PDF](https://www.rba.gov.au/publications/rdp/2009/pdf/rdp2009-06.pdf)
- RBA RDP 2010-03: [Modelling Inflation in Australia](https://www.rba.gov.au/publications/rdp/2010/pdf/rdp2010-03.pdf)
- RBA Bulletin 2019: [Explaining Low Inflation Using Models](https://www.rba.gov.au/publications/bulletin/2019/jun/explaining-low-inflation-using-models.html)
- Medeiros et al. (2021): [JBES 39(1), RePEc](https://ideas.repec.org/a/taf/jnlbes/v39y2021i1p98-119.html)
- Aparicio and Bertolotto (2020): [IJF 36(2), RePEc](https://ideas.repec.org/a/eee/intfor/v36y2020i2p232-247.html)
- Macias, Stelmasiak and Szafranek (2023): [IJF 39(2), RePEc](https://ideas.repec.org/a/eee/intfor/v39y2023i2p809-826.html), [NBP WP 302](https://static.nbp.pl/publikacje/materialy-i-studia/302_en.pdf)
- Powell et al. (2018): [JRSS A 181(3), White Rose](https://eprints.whiterose.ac.uk/123789/)
- Cavallo, A. (2018). Scraped Data and Sticky Prices: [NBER w21490](https://www.nber.org/papers/w21490)
- Cleveland Fed: [WP 15-19r](https://www.clevelandfed.org/-/media/project/clevelandfedtenant/clevelandfedsite/publications/working-papers/2016/wp1519r.pdf), [WP 23-34](https://www.clevelandfed.org/-/media/project/clevelandfedtenant/clevelandfedsite/publications/working-papers/2023/wp2334.pdf)

---

## 11. Limitations

**Data**
- Most retailers have no data in June–July, and January–February is almost entirely imputed. Only Gürmar was scraped
  throughout, and Gürmar's scraper had a pagination failure from 6 May to 17 August.
- Product identity is matched by name; a renamed product's series breaks (a change is lost, no false change appears).
- Some products have no subcategory code; in the daily index 42% of products have no TÜİK subclass.
- Branch weights concentrate on discount chains: A101 alone is 87% of the daily index in April (BİM is not scraped, Şok is
  sparse).
- **Two official food series disagree and should be checked.** The TÜİK group table in Section 2.5
  (`tuik_cpi_division_mom.csv`) gives food April 3.70, May −0.48, June 0.17; the weighted average of the 49 subclasses in
  Section 5.6 gives April 3.51, May 0.69, June 0.98. The gap of about 1 pp in May and June suggests a transcription error in
  one of the sources.
- TÜİK values were copied by hand from the portal and bulletins (August and September headline CPI both appear as 1.84 on
  the portal).

**Imputation**
- The Wayback accuracy test (2.1) was not completed.
- In the June–July gap the shape of the daily path depends on official monthly figures; filled days carry no independent
  information about those months and are therefore excluded from forecast scoring.
- Backcast groups (02, 06, 07, 09, 10, 11, 12 and the first months of the others) copy TÜİK and are not independent
  measurements (see the backcast share in Appendix C).
- The clothing fix (2.5) corrects only the total; monthly timing is noisy. Extreme values such as personal care in July
  (−23.5% observed) and October (+19.0%) and clothing in June (−16.1% observed) need separate checking.

**Models**
- The product-level baseline used a sample (at most 300 products per subcategory); model orders were fixed, no
  hyperparameter search. The linear fill was extended beyond the window; within-window interpolation was not tried.
- Daily food index: 187 usable days and a 71-day hole. A monthly ARIMA (8 points) is impossible; forecasts beyond about
  30 days are uninformative. Linear interpolation over gaps can create artificial autocorrelation.
- The subclass metric (Section 5) measures how close the data is to TÜİK, not model skill; multi-step forecasting has not
  yet been done.
- Target-days analysis: 2–6 origins per chain, each day of the month observed 2–7 times; the long-horizon test is a single
  35-day split. Annual effects (January price rises, July wage adjustments) were never observed.
- Basket index (Section 9): the test covers 30 days and coincides with the sharp rise at the end of October; data
  irregularities were not cleaned; because `index_fixed` has only 4 groups, the TÜİK-weighted bottom-up was done only for
  `index_full`.
- External prior experiment: the November test is 26 days; one-step Diebold-Mariano p-values are above 0.05 (0.13–0.56).
  The gain shows up mainly at 7- and 14-day horizons. Damped-trend ETS combined with the prior over-corrects.

## 12. Next steps

1. **Finish the imputation work:** fit the forecasting models on the 20 draws and combine with Rubin's rules
   (`run.py --impute mi`); hold-out validation by deleting and re-imputing September–October (cumulative change, daily
   variance ratio, lag-1 and lag-7 autocorrelation, 90% band coverage; against a straight line); masked vs imputed
   comparison (ARIMA order, GARCH, VAR, 30-day forecast); update `docs/imputation.md` with all-group results.
2. **Fill the January gap with the food CPI (A2)** and update the product-level full panel.
3. Train the product-level models on the **forward fill (and controlled backward fill)** variant and compare with NaN.
4. **Multi-step forecasts from the start of the month**, then evaluate subclass monthly inflation against TÜİK with the
   benchmarks of Section 5.
5. **Exogenous variables:** day of week / day of month, the chain's price-change day (Section 3), exchange rate, Brent,
   minimum-wage dummies, the TÜİK seasonal prior (a first step was taken in Section 8). Once data reaches 18–24 months:
   monthly SARIMA and ARIMAX.
6. **VARMA on COICOP subgroups** (bread, meat, vegetables; `food_returns_by_subgroup.csv` is ready) to study cross-sector
   pass-through.
7. Rebuild the index with **regular (non-promotional) prices** where scrapers provide them (Macrocenter `RegularPrice`,
   A101 `normal_fiyat`, Hapeloğlu `regular_price`).
8. A separate source (wholesale market prices) or model for **fresh fruit and vegetables**; check outliers such as the
   August coffee jump and the disagreement between the two official food series in Section 11.
9. Close the June–July scraping gap at the source.

## 13. Files and reproduction

**Code in this repository (`InflationForecasting`):**

| Topic | Code | Output / document |
|---|---|---|
| Upstream data access | `src/upstream.py` | – |
| Price-change days (Kadir) | `src/target_days/` (`stores.py`, `evaluate.py`, `long_horizon.py`, `calendar.py`) | `docs/analysis.md`, `reports/target_days/` |
| Daily indices, 13 groups (Onur) | `src/forecasting/build_index.py` | `reports/forecasting/food_*.csv`, `reports/index/<group>/` |
| ARIMA, VARIMA, GARCH, backtest (Onur) | `src/forecasting/models.py`, `run.py` | `docs/forecasting.md`, `reports/forecasting/` |
| June–July imputation (Onur) | `src/forecasting/impute.py`, `tuik_cpi_division_mom.csv` | `docs/imputation.md`, `reports/index/<group>/imputation_summary.json`, `imputed_draws.parquet` |
| Paper windows (Onur) | `src/forecasting/paper_windows.py` | `reports/index/paper_windows*.csv`, `reports/paper_windows_tables.html/.pdf` |
| Store-weighted prototype (Onur) | `src/store_weighted/` | `docs/store_weighted/`, `reports/store_weighted/` |

```bash
uv run python -m src.target_days.stores        # raw data → data/processed/all_stores_*.parquet
uv run python -m src.target_days.evaluate      # chain × day rates, rule comparison
uv run python -m src.target_days.long_horizon  # Feb–Jun → Aug–Oct test
uv run python -m src.forecasting.run --rebuild # daily food index + ARIMA/VAR/GARCH (~5 min)
```

**Code for `RAPOR_imputasyon_ve_tahmin.md` (Arhan)** (Sections 2.1–2.4, 4, 5; not in this repository, in the report's own
working copy):

| Topic | Code | Output |
|---|---|---|
| Full-panel imputation | `src/imputation/build_panel.py`, `impute.py`, `wayback_*.py` | `data/processed/imputed/`, `reports/imputation/` |
| Basket-weighted shares | `src/imputation/weighted_share.py`, `plot_imputed_share.py` | `reports/imputation/*.png`, `*.csv` |
| First-of-month panel | `src/imputation/first_of_month.py` | `data/processed/first_of_month.parquet` |
| January-gap backtest | `src/backfill_test/` | `docs/backfill_test.md` |
| Food panel | `src/forecasting/load_food.py` | `data/processed/food_scraped.parquet` |
| Scenarios | `src/forecasting/scenarios.py` | `data/processed/food_selection.parquet` |
| Models | `src/forecasting/run_baseline.py` | `data/processed/food_baseline_errors.parquet` |
| Report and metrics | `src/forecasting/report_baseline.py`, `metrics_all.py` | `reports/model_metrics.*` |
| TÜİK official values | `src/forecasting/tuik_official.py` | `data/processed/tuik_subclass_mom.csv` |
| TÜİK comparison | `src/forecasting/compare_tuik.py`, `index_fill_vs_tuik.py` | `reports/tuik_method_scores.csv` |
| Subclass inflation tables | `src/forecasting/subclass_tables.py` | `reports/_fragments/*.md` (Section 5 and Appendices A–B) |

```bash
uv run python -m src.forecasting.load_food          # food panel
uv run python -m src.forecasting.scenarios          # product selection
uv run python -m src.forecasting.run_baseline       # models (~1 hour, on the sample)
uv run python -m src.forecasting.report_baseline    # log-error tables
uv run python -m src.forecasting.metrics_all        # all metrics
uv run python -m src.forecasting.compare_tuik       # team web index vs TÜİK
uv run python -m src.forecasting.index_fill_vs_tuik # raw vs forward fill vs TÜİK
uv run python -m src.forecasting.subclass_tables    # subclass inflation tables
```

**External prior experiment (Doruk)** (Section 8; in the `colab_pack/` folder, not in this repository): notebook
`colab_pack/04_dissal_prior_ve_tatil_transferi.ipynb`, generator script `07_generate_external_prior_notebook.py`, prior data
`colab_pack/data/tuik_coicop_2015_2025.csv`, results in `colab_pack/outputs/`.

**Basket-index AutoARIMA study (Kenan)** (Section 9): `rapor_auto_arima.md`; data `basket_index_daily.csv` and figures are in
Kenan's working folder, not in this repository.

---

## Appendix A. Monthly subclass inflation rates (TÜİK and web indices)

Monthly change (%) of the 49 food and non-alcoholic beverage subclasses. Team: InflationResearchStudy web index; Raw and Forward fill: our scraped food panel (scenario: no filter). – = could not be computed for that month. Weight: TÜİK 2026 basket weight (whole basket = 100).

### March 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | -0.69 | 0.47 | 1.16 | 1.00 | 1.69 |
| 01112 | Flour of cereals | 0.360 | -3.03 | 1.71 | 0.94 | 0.84 | 3.87 |
| 01113 | Bread and bakery products | 3.387 | 0.28 | 0.56 | 0.34 | 0.35 | 0.07 |
| 01114 | Breakfast cereals | 0.028 | 5.95 | 3.52 | 2.27 | 2.17 | -3.78 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 0.04 | 1.60 | 1.43 | 1.23 | 1.19 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 5.85 | 1.89 | 2.10 | 2.09 | -3.76 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 0.76 | 1.50 | 1.61 | 1.74 | 0.98 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 0.91 | 0.20 | 0.22 | 0.64 | -0.27 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 2.56 | 0.15 | 0.35 | 0.04 | -2.52 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | -9.94 | 2.41 | 1.68 | 1.46 | 11.40 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | -0.79 | 4.72 | 4.07 | 4.06 | 4.85 |
| 01141 | Raw and whole milk | 0.520 | 1.49 | 0.68 | 0.66 | 0.65 | -0.84 |
| 01142 | Skimmed milk | 0.056 | 4.59 | 2.10 | 2.23 | 1.56 | -3.03 |
| 01143 | Other milks and cream | 0.053 | 1.08 | 1.87 | 2.23 | 2.04 | 0.96 |
| 01145 | Cheese | 1.497 | 1.82 | 1.63 | 1.47 | 1.47 | -0.35 |
| 01146 | Yoghurt and similar products | 0.491 | -1.27 | 0.63 | 0.40 | 0.41 | 1.68 |
| 01147 | Milk-based desserts and beverages | 0.058 | 2.32 | 2.20 | 1.88 | 1.80 | -0.52 |
| 01148 | Eggs | 0.601 | 2.46 | 0.20 | 0.24 | 0.06 | -2.40 |
| 01151 | Vegetable oils | 0.996 | -1.14 | 1.11 | 1.02 | 0.89 | 2.03 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 3.02 | 1.36 | 1.24 | 0.93 | -2.09 |
| 01153 | Margarine | 0.073 | -2.63 | 0.78 | 0.89 | 0.75 | 3.38 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 1.39 | 1.50 | 0.67 | 0.36 | -1.03 |
| 01162 | Citrus fruits, fresh | 0.270 | -1.18 | 0.31 | 0.62 | 0.52 | 1.70 |
| 01163 | Stone fruits and pome fruits… | 0.506 | 1.55 | 1.45 | 1.39 | 1.28 | -0.27 |
| 01164 | Berries, fresh | 0.056 | 0.72 | 0.69 | 1.01 | 0.63 | -0.09 |
| 01165 | Other fruits, fresh | 0.362 | -0.86 | 1.31 | 1.91 | 1.94 | 2.80 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | -0.84 | 1.92 | 1.80 | 1.97 | 2.81 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 1.12 | 0.80 | 0.76 | 0.65 | -0.47 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 23.34 | 4.75 | 11.65 | 10.85 | -12.49 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | 2.92 | 6.89 | 9.38 | 9.48 | 6.56 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | 4.44 | 1.38 | 1.44 | 1.60 | -2.84 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 1.63 | 2.49 | 3.22 | 2.73 | 1.10 |
| 01175 | Tubers | 0.352 | 1.16 | 0.87 | 0.94 | 0.84 | -0.32 |
| 01176 | Pulses | 0.217 | -0.24 | 0.78 | 0.82 | 0.74 | 0.98 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 2.53 | 0.50 | 0.56 | 0.51 | -2.02 |
| 01181 | Sugar | 0.354 | -0.48 | 0.01 | -0.17 | -0.18 | 0.30 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 0.38 | 0.85 | 0.79 | 0.53 | 0.15 |
| 01184 | Nut purées, nut butters and… | 0.064 | -0.58 | 1.03 | 0.94 | 0.65 | 1.23 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | -2.44 | 0.65 | 0.56 | 0.41 | 2.85 |
| 01186 | Ice, ice cream and sorbet | 0.213 | 3.53 | 1.01 | 0.20 | 0.14 | -3.39 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | -1.92 | 1.03 | 1.41 | 1.47 | 3.39 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 4.43 | 4.44 | 4.92 | 4.78 | 0.35 |
| 01192 | Baby food | 0.088 | -0.78 | 0.73 | 1.28 | 1.29 | 2.07 |
| 01193 | Salt, condiments and sauces | 0.132 | 4.10 | 2.26 | 2.29 | 2.10 | -2.00 |
| 01194 | Spices, culinary herbs and… | 0.175 | -0.20 | 2.65 | 3.10 | 3.43 | 3.63 |
| 01199 | Other food products n.e.c.… | 0.069 | -1.10 | 2.15 | 1.71 | 1.77 | 2.87 |
| 01210 | Fruit and vegetable juices | 0.183 | 2.07 | 1.04 | 1.23 | 1.23 | -0.84 |
| 01220 | Coffee | 0.337 | 0.32 | 0.66 | 0.58 | 0.39 | 0.07 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 0.12 | 0.44 | 0.61 | 0.53 | 0.41 |

Forward fill: mean absolute difference 2.26 pp, correlation 0.61, sign agreement 65%.

### April 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 0.22 | 1.35 | 1.24 | 0.59 | 0.37 |
| 01112 | Flour of cereals | 0.360 | 2.57 | 0.73 | 0.40 | 0.03 | -2.54 |
| 01113 | Bread and bakery products | 3.387 | 6.70 | 1.69 | 1.94 | 0.63 | -6.07 |
| 01114 | Breakfast cereals | 0.028 | 3.58 | 2.20 | 3.36 | 1.07 | -2.51 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 0.33 | -0.13 | -0.04 | -0.14 | -0.47 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 4.49 | 1.28 | 1.39 | 0.77 | -3.72 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 1.47 | 2.09 | 1.84 | 0.73 | -0.74 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 1.19 | 3.06 | 3.16 | 1.70 | 0.51 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 0.66 | 2.41 | 2.06 | 0.56 | -0.10 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | 7.08 | 1.97 | 2.61 | 1.49 | -5.59 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 2.41 | 2.81 | 3.25 | 1.71 | -0.70 |
| 01141 | Raw and whole milk | 0.520 | 2.62 | 2.11 | 2.05 | 1.02 | -1.60 |
| 01142 | Skimmed milk | 0.056 | 2.21 | -0.12 | -0.05 | -0.81 | -3.02 |
| 01143 | Other milks and cream | 0.053 | 0.24 | 1.72 | 1.46 | 0.71 | 0.47 |
| 01145 | Cheese | 1.497 | 3.49 | 1.17 | 1.07 | 0.36 | -3.13 |
| 01146 | Yoghurt and similar products | 0.491 | 1.24 | 1.43 | 1.10 | 0.07 | -1.17 |
| 01147 | Milk-based desserts and beverages | 0.058 | 4.41 | 1.17 | 1.66 | 0.63 | -3.78 |
| 01148 | Eggs | 0.601 | -11.14 | -3.38 | -2.96 | -1.44 | 9.70 |
| 01151 | Vegetable oils | 0.996 | 2.42 | 1.77 | 2.11 | 0.81 | -1.61 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 2.50 | 2.60 | 2.50 | 1.20 | -1.30 |
| 01153 | Margarine | 0.073 | 9.27 | 9.03 | 9.16 | 3.99 | -5.28 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 14.63 | 5.13 | 4.44 | 2.10 | -12.53 |
| 01162 | Citrus fruits, fresh | 0.270 | 7.46 | 2.85 | 2.98 | 1.45 | -6.01 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -0.78 | 1.23 | 1.03 | 0.36 | 1.14 |
| 01164 | Berries, fresh | 0.056 | 6.83 | 1.17 | 1.44 | 0.43 | -6.40 |
| 01165 | Other fruits, fresh | 0.362 | 6.66 | 1.55 | 1.26 | 0.82 | -5.84 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 0.90 | 1.59 | 1.91 | 1.05 | 0.15 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 0.73 | 0.78 | 1.39 | 0.48 | -0.25 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 4.16 | 3.94 | 7.08 | 4.91 | 0.75 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | 6.70 | -0.52 | -2.92 | -0.69 | -7.39 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | 2.00 | -0.55 | 0.10 | 0.12 | -1.88 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 5.98 | -0.35 | 0.11 | 0.42 | -5.56 |
| 01175 | Tubers | 0.352 | 12.25 | 1.00 | 1.38 | 1.02 | -11.23 |
| 01176 | Pulses | 0.217 | 1.39 | 0.72 | 0.21 | -0.03 | -1.42 |
| 01179 | Preserved or processed vegetable products… | 0.439 | -0.79 | 0.74 | 0.83 | 0.16 | 0.95 |
| 01181 | Sugar | 0.354 | 0.87 | -0.05 | -0.08 | 0.04 | -0.83 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 2.72 | 2.71 | 2.78 | 1.35 | -1.37 |
| 01184 | Nut purées, nut butters and… | 0.064 | -0.30 | 1.19 | 1.31 | 0.45 | 0.75 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | 4.03 | 0.92 | 0.79 | 0.13 | -3.90 |
| 01186 | Ice, ice cream and sorbet | 0.213 | -1.29 | 1.15 | 1.39 | -0.15 | 1.14 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | -0.25 | 1.75 | 1.52 | 0.74 | 0.99 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 4.48 | 1.32 | 1.88 | 0.54 | -3.94 |
| 01192 | Baby food | 0.088 | -0.13 | 1.15 | 1.29 | -0.25 | -0.12 |
| 01193 | Salt, condiments and sauces | 0.132 | 0.54 | 2.12 | 2.37 | 1.35 | 0.81 |
| 01194 | Spices, culinary herbs and… | 0.175 | 1.75 | 1.22 | 0.40 | 0.09 | -1.66 |
| 01199 | Other food products n.e.c.… | 0.069 | 0.82 | 1.24 | 1.50 | 0.39 | -0.43 |
| 01210 | Fruit and vegetable juices | 0.183 | 0.72 | 1.47 | 1.58 | 0.73 | 0.01 |
| 01220 | Coffee | 0.337 | -0.04 | 0.52 | 0.43 | -0.72 | -0.68 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 2.54 | 2.51 | 2.32 | 1.08 | -1.46 |

Forward fill: mean absolute difference 2.73 pp, correlation 0.48, sign agreement 84%.

### May 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 1.30 | 0.76 | 0.16 | -0.05 | -1.35 |
| 01112 | Flour of cereals | 0.360 | 1.38 | 0.34 | 0.83 | 0.60 | -0.78 |
| 01113 | Bread and bakery products | 3.387 | 2.70 | 1.35 | 1.48 | 0.90 | -1.80 |
| 01114 | Breakfast cereals | 0.028 | -2.96 | 0.85 | 0.63 | 0.57 | 3.53 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 4.58 | 5.89 | 5.87 | 3.07 | -1.51 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | -1.81 | 1.78 | 1.80 | 1.02 | 2.83 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 5.21 | 3.00 | 3.12 | 2.06 | -3.15 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 0.79 | -0.23 | -0.42 | -0.18 | -0.97 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 1.61 | 2.06 | 2.24 | 1.36 | -0.25 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | 2.99 | -2.86 | -1.10 | -0.64 | -3.63 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 0.67 | 4.99 | 4.48 | 2.60 | 1.93 |
| 01141 | Raw and whole milk | 0.520 | 5.42 | 4.54 | 4.34 | 2.56 | -2.86 |
| 01142 | Skimmed milk | 0.056 | 6.41 | 3.90 | 3.63 | 1.75 | -4.66 |
| 01143 | Other milks and cream | 0.053 | 6.67 | 2.33 | 3.08 | 1.72 | -4.95 |
| 01145 | Cheese | 1.497 | 2.83 | 3.10 | 3.26 | 2.08 | -0.75 |
| 01146 | Yoghurt and similar products | 0.491 | 7.99 | 4.69 | 5.51 | 3.11 | -4.88 |
| 01147 | Milk-based desserts and beverages | 0.058 | 4.92 | 2.87 | 3.00 | 1.84 | -3.08 |
| 01148 | Eggs | 0.601 | 5.29 | 1.27 | 1.26 | 0.88 | -4.41 |
| 01151 | Vegetable oils | 0.996 | 1.03 | 1.40 | 1.47 | 0.80 | -0.23 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 4.36 | 2.81 | 3.02 | 1.95 | -2.41 |
| 01153 | Margarine | 0.073 | -0.30 | -1.37 | -1.19 | -0.39 | -0.09 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 8.64 | 1.45 | -0.45 | 0.06 | -8.58 |
| 01162 | Citrus fruits, fresh | 0.270 | 6.66 | 0.45 | -0.12 | 0.18 | -6.48 |
| 01163 | Stone fruits and pome fruits… | 0.506 | 0.69 | -0.59 | 0.04 | -0.01 | -0.70 |
| 01164 | Berries, fresh | 0.056 | 8.07 | 0.99 | 1.40 | 0.53 | -7.54 |
| 01165 | Other fruits, fresh | 0.362 | 4.75 | 0.67 | -0.45 | -0.08 | -4.83 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 7.96 | -0.01 | -0.28 | -0.13 | -8.09 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 0.91 | 0.00 | 0.17 | 0.12 | -0.79 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | -15.54 | -0.03 | -0.68 | -0.57 | 14.97 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | -22.21 | -1.48 | -5.84 | -2.45 | 19.76 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -19.97 | 1.83 | -0.31 | -0.14 | 19.83 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 13.97 | 1.72 | 1.78 | 0.65 | -13.32 |
| 01175 | Tubers | 0.352 | 6.70 | 2.19 | 2.65 | 2.77 | -3.93 |
| 01176 | Pulses | 0.217 | 1.82 | -0.24 | -0.53 | -0.33 | -2.15 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 2.55 | 1.96 | 1.99 | 1.12 | -1.43 |
| 01181 | Sugar | 0.354 | 0.09 | 1.30 | 0.99 | 0.65 | 0.56 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 2.98 | 1.14 | 1.46 | 0.79 | -2.19 |
| 01184 | Nut purées, nut butters and… | 0.064 | 1.13 | -0.08 | -0.35 | -0.09 | -1.22 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | -3.14 | 0.39 | 0.15 | 0.19 | 3.33 |
| 01186 | Ice, ice cream and sorbet | 0.213 | -2.65 | 2.01 | 1.54 | 0.69 | 3.34 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 4.60 | 0.27 | 0.37 | 0.15 | -4.45 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | -0.32 | 1.72 | 1.95 | 0.96 | 1.28 |
| 01192 | Baby food | 0.088 | 1.96 | 1.55 | 0.88 | 0.52 | -1.44 |
| 01193 | Salt, condiments and sauces | 0.132 | 8.66 | 1.93 | 1.92 | 1.10 | -7.56 |
| 01194 | Spices, culinary herbs and… | 0.175 | 3.67 | 1.84 | 0.57 | 0.11 | -3.56 |
| 01199 | Other food products n.e.c.… | 0.069 | 0.88 | 0.27 | 0.54 | 0.44 | -0.44 |
| 01210 | Fruit and vegetable juices | 0.183 | 1.64 | 1.76 | 2.05 | 1.01 | -0.63 |
| 01220 | Coffee | 0.337 | -1.67 | 1.09 | 1.12 | 0.64 | 2.31 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 1.33 | 2.53 | 2.59 | 1.49 | 0.16 |

Forward fill: mean absolute difference 3.98 pp, correlation 0.50, sign agreement 71%.

### June 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 1.72 | 0.27 | 0.28 | -0.60 | -2.32 |
| 01112 | Flour of cereals | 0.360 | 2.89 | 0.67 | 0.62 | 0.16 | -2.73 |
| 01113 | Bread and bakery products | 3.387 | 1.40 | 0.96 | 0.93 | 0.19 | -1.21 |
| 01114 | Breakfast cereals | 0.028 | 4.18 | 3.02 | 2.38 | -0.14 | -4.32 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 2.49 | 1.69 | 1.69 | 0.43 | -2.06 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | -0.70 | 1.85 | 1.94 | 0.18 | 0.88 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 3.17 | 1.80 | 1.94 | 0.71 | -2.46 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 0.26 | 3.97 | 3.97 | 1.31 | 1.05 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 3.24 | 1.85 | 1.85 | 0.57 | -2.67 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | 1.77 | 0.15 | 0.27 | 0.40 | -1.37 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 8.05 | 1.48 | 1.89 | 0.86 | -7.19 |
| 01141 | Raw and whole milk | 0.520 | 1.74 | 2.05 | 2.33 | 0.49 | -1.25 |
| 01142 | Skimmed milk | 0.056 | 0.85 | 0.22 | -0.08 | -0.61 | -1.46 |
| 01143 | Other milks and cream | 0.053 | 1.73 | 0.32 | 0.19 | 0.25 | -1.48 |
| 01145 | Cheese | 1.497 | 4.36 | 1.67 | 1.63 | 0.62 | -3.74 |
| 01146 | Yoghurt and similar products | 0.491 | 2.87 | 1.57 | 1.57 | 0.84 | -2.03 |
| 01147 | Milk-based desserts and beverages | 0.058 | 1.61 | 0.93 | 0.88 | 0.27 | -1.34 |
| 01148 | Eggs | 0.601 | -2.57 | 0.48 | 0.48 | 0.75 | 3.32 |
| 01151 | Vegetable oils | 0.996 | 2.17 | 0.29 | 0.29 | 0.15 | -2.02 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 2.84 | 1.78 | 1.78 | 0.77 | -2.07 |
| 01153 | Margarine | 0.073 | 2.76 | 0.36 | 0.36 | -0.39 | -3.15 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | -9.54 | -1.59 | -1.36 | -0.91 | 8.63 |
| 01162 | Citrus fruits, fresh | 0.270 | 12.85 | 1.82 | 1.82 | 0.26 | -12.59 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -2.30 | 0.48 | 0.48 | -0.46 | 1.84 |
| 01164 | Berries, fresh | 0.056 | -10.55 | -0.39 | -0.38 | -0.13 | 10.42 |
| 01165 | Other fruits, fresh | 0.362 | 54.26 | -2.23 | -2.23 | -0.02 | -54.28 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 0.56 | -1.14 | -0.98 | -0.10 | -0.66 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 1.38 | 0.59 | 0.54 | 0.03 | -1.35 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | -24.80 | -3.12 | -3.12 | -0.30 | 24.50 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | -37.64 | -3.39 | -3.55 | -1.69 | 35.95 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -14.21 | 0.31 | -0.86 | -0.06 | 14.15 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 17.35 | 3.86 | 7.86 | 0.58 | -16.77 |
| 01175 | Tubers | 0.352 | 44.55 | 2.48 | 2.48 | 0.79 | -43.76 |
| 01176 | Pulses | 0.217 | 0.00 | 0.88 | 0.52 | -0.43 | -0.43 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 3.06 | 0.83 | 0.80 | 0.22 | -2.84 |
| 01181 | Sugar | 0.354 | 4.06 | 2.84 | 2.92 | 0.59 | -3.47 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 3.25 | 0.44 | 0.25 | 0.08 | -3.17 |
| 01184 | Nut purées, nut butters and… | 0.064 | 1.51 | -2.07 | -2.01 | -0.23 | -1.74 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | 4.90 | 1.00 | 0.89 | 0.24 | -4.66 |
| 01186 | Ice, ice cream and sorbet | 0.213 | 6.27 | 0.12 | 0.20 | 0.07 | -6.20 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | -1.94 | 0.42 | 0.43 | 0.00 | 1.94 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 2.56 | 0.26 | 0.27 | 0.30 | -2.26 |
| 01192 | Baby food | 0.088 | -0.30 | 2.55 | 2.38 | 0.36 | 0.66 |
| 01193 | Salt, condiments and sauces | 0.132 | 3.61 | 0.83 | 0.84 | 0.09 | -3.52 |
| 01194 | Spices, culinary herbs and… | 0.175 | -0.12 | 0.72 | 0.67 | -0.03 | 0.09 |
| 01199 | Other food products n.e.c.… | 0.069 | 6.90 | 1.46 | 1.48 | 0.47 | -6.43 |
| 01210 | Fruit and vegetable juices | 0.183 | 0.61 | 1.43 | 1.52 | -0.12 | -0.73 |
| 01220 | Coffee | 0.337 | 0.90 | 1.11 | 1.13 | -0.22 | -1.12 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 5.88 | 4.62 | 4.52 | 0.59 | -5.29 |

Forward fill: mean absolute difference 6.52 pp, correlation 0.45, sign agreement 71%.

### July 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | -1.30 | – | – | 0.01 | 1.31 |
| 01112 | Flour of cereals | 0.360 | 2.63 | – | – | 0.01 | -2.62 |
| 01113 | Bread and bakery products | 3.387 | 1.08 | -1.21 | -2.73 | 0.01 | -1.07 |
| 01114 | Breakfast cereals | 0.028 | -2.46 | – | – | 0.02 | 2.48 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | -2.98 | -9.45 | -9.45 | 0.00 | 2.98 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | -1.22 | -1.20 | -1.20 | -0.02 | 1.20 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 0.87 | -4.98 | -4.98 | -0.01 | -0.88 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 0.26 | – | – | -0.00 | -0.26 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 3.18 | – | – | -0.00 | -3.18 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | -0.04 | – | – | 0.00 | 0.04 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | -0.37 | – | – | 0.01 | 0.38 |
| 01141 | Raw and whole milk | 0.520 | -0.11 | – | – | 0.02 | 0.13 |
| 01142 | Skimmed milk | 0.056 | -0.48 | – | – | 0.00 | 0.48 |
| 01143 | Other milks and cream | 0.053 | -3.10 | 0.00 | 0.00 | -0.01 | 3.09 |
| 01145 | Cheese | 1.497 | 1.07 | – | – | 0.00 | -1.07 |
| 01146 | Yoghurt and similar products | 0.491 | 0.95 | 5.15 | 5.15 | 0.02 | -0.93 |
| 01147 | Milk-based desserts and beverages | 0.058 | -0.75 | – | 0.00 | 0.01 | 0.76 |
| 01148 | Eggs | 0.601 | -10.99 | – | – | -0.00 | 10.99 |
| 01151 | Vegetable oils | 0.996 | -3.07 | 0.00 | 0.00 | 0.00 | 3.07 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 0.59 | – | – | 0.00 | -0.59 |
| 01153 | Margarine | 0.073 | 1.43 | – | – | 0.00 | -1.43 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | -11.76 | 4.51 | 4.51 | 0.02 | 11.78 |
| 01162 | Citrus fruits, fresh | 0.270 | -12.97 | 16.25 | 16.25 | 0.01 | 12.98 |
| 01163 | Stone fruits and pome fruits… | 0.506 | 3.68 | 9.77 | 9.77 | 0.01 | -3.67 |
| 01164 | Berries, fresh | 0.056 | 5.08 | 0.00 | 0.00 | 0.01 | -5.07 |
| 01165 | Other fruits, fresh | 0.362 | -20.44 | 1.54 | 1.54 | -0.05 | 20.39 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 0.93 | – | – | -0.05 | -0.98 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 1.35 | – | – | 0.01 | -1.34 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | -10.29 | – | – | -0.00 | 10.29 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | 14.53 | 27.84 | 27.84 | 0.01 | -14.52 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -2.50 | – | – | -0.00 | 2.50 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 25.87 | 6.96 | 6.96 | -0.01 | -25.88 |
| 01175 | Tubers | 0.352 | 21.63 | – | – | 0.00 | -21.63 |
| 01176 | Pulses | 0.217 | -0.83 | – | -11.42 | 0.00 | 0.83 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 0.32 | -0.00 | -0.00 | 0.00 | -0.32 |
| 01181 | Sugar | 0.354 | 3.25 | – | – | 0.03 | -3.22 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | -1.26 | – | 1.17 | 0.01 | 1.27 |
| 01184 | Nut purées, nut butters and… | 0.064 | -0.03 | 0.85 | 0.85 | 0.01 | 0.04 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | -2.87 | 0.00 | 0.00 | 0.01 | 2.88 |
| 01186 | Ice, ice cream and sorbet | 0.213 | -1.79 | 0.00 | 3.67 | 0.01 | 1.80 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 0.96 | – | – | 0.01 | -0.95 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | -2.36 | – | – | -0.00 | 2.36 |
| 01192 | Baby food | 0.088 | 3.47 | 2.57 | 2.21 | 0.10 | -3.37 |
| 01193 | Salt, condiments and sauces | 0.132 | 1.48 | – | – | 0.00 | -1.48 |
| 01194 | Spices, culinary herbs and… | 0.175 | -1.47 | – | – | 0.01 | 1.48 |
| 01199 | Other food products n.e.c.… | 0.069 | 1.80 | – | – | 0.03 | -1.77 |
| 01210 | Fruit and vegetable juices | 0.183 | 5.64 | – | -0.00 | 0.02 | -5.62 |
| 01220 | Coffee | 0.337 | 3.87 | 0.00 | 0.00 | 0.01 | -3.86 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 9.96 | – | 10.70 | 0.03 | -9.93 |

Forward fill: mean absolute difference 4.31 pp, correlation 0.18, sign agreement 51%.

### August 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 2.10 | – | – | 2.59 | 0.49 |
| 01112 | Flour of cereals | 0.360 | 2.03 | – | – | 3.14 | 1.11 |
| 01113 | Bread and bakery products | 3.387 | 0.69 | 1.89 | 1.21 | 1.05 | 0.36 |
| 01114 | Breakfast cereals | 0.028 | 5.00 | – | – | 2.32 | -2.68 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 4.36 | -4.71 | -4.71 | 0.86 | -3.50 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 2.20 | 5.30 | 5.30 | 1.08 | -1.12 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | -0.52 | -1.69 | -1.69 | 2.26 | 2.78 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 0.52 | – | – | -2.02 | -2.54 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | -0.61 | – | – | 2.14 | 2.75 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | -0.21 | 7.57 | 7.57 | -0.27 | -0.06 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | -0.87 | – | – | 1.45 | 2.32 |
| 01141 | Raw and whole milk | 0.520 | 1.86 | – | – | 1.19 | -0.67 |
| 01142 | Skimmed milk | 0.056 | 0.99 | – | 22.28 | 0.73 | -0.26 |
| 01143 | Other milks and cream | 0.053 | 2.15 | 1.58 | 1.58 | 0.84 | -1.31 |
| 01145 | Cheese | 1.497 | 3.06 | – | – | 2.23 | -0.83 |
| 01146 | Yoghurt and similar products | 0.491 | 0.93 | 4.35 | 4.35 | 1.43 | 0.50 |
| 01147 | Milk-based desserts and beverages | 0.058 | 0.55 | – | 25.00 | 1.80 | 1.25 |
| 01148 | Eggs | 0.601 | 15.70 | – | – | 0.62 | -15.08 |
| 01151 | Vegetable oils | 0.996 | 4.91 | 0.00 | 0.00 | 1.44 | -3.47 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | -0.37 | – | – | 1.46 | 1.83 |
| 01153 | Margarine | 0.073 | -2.36 | – | – | 1.76 | 4.12 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | -1.92 | 9.66 | 9.66 | 2.72 | 4.64 |
| 01162 | Citrus fruits, fresh | 0.270 | -17.92 | 15.56 | 15.56 | 1.30 | 19.22 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -10.10 | -0.00 | 0.00 | 0.27 | 10.37 |
| 01164 | Berries, fresh | 0.056 | -12.78 | 0.00 | 0.00 | 1.29 | 14.07 |
| 01165 | Other fruits, fresh | 0.362 | -21.50 | -15.87 | -15.87 | -0.32 | 21.18 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | -0.07 | – | – | 0.77 | 0.84 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 0.32 | – | – | 0.69 | 0.37 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 0.40 | – | – | -1.89 | -2.29 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | -7.16 | 1.03 | 1.03 | 1.06 | 8.22 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -8.84 | – | – | 2.54 | 11.38 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | -2.99 | 0.99 | 0.99 | 1.56 | 4.55 |
| 01175 | Tubers | 0.352 | -3.67 | – | – | 2.33 | 6.00 |
| 01176 | Pulses | 0.217 | 1.60 | – | – | 1.58 | -0.02 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 2.03 | 0.00 | 0.00 | 1.59 | -0.44 |
| 01181 | Sugar | 0.354 | 1.91 | – | – | 3.33 | 1.42 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 3.24 | – | -0.69 | 1.43 | -1.81 |
| 01184 | Nut purées, nut butters and… | 0.064 | 1.82 | – | – | 1.58 | -0.24 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | 2.13 | 5.74 | 5.74 | 0.66 | -1.47 |
| 01186 | Ice, ice cream and sorbet | 0.213 | -0.03 | 0.00 | 0.26 | 0.45 | 0.48 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 2.83 | – | – | 1.33 | -1.50 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | -0.41 | – | – | 2.98 | 3.39 |
| 01192 | Baby food | 0.088 | -0.11 | 3.95 | 4.57 | 1.80 | 1.91 |
| 01193 | Salt, condiments and sauces | 0.132 | 0.88 | – | – | 2.69 | 1.81 |
| 01194 | Spices, culinary herbs and… | 0.175 | 0.82 | – | – | 0.79 | -0.03 |
| 01199 | Other food products n.e.c.… | 0.069 | 0.12 | – | – | 2.37 | 2.25 |
| 01210 | Fruit and vegetable juices | 0.183 | 1.76 | – | 0.00 | 2.16 | 0.40 |
| 01220 | Coffee | 0.337 | 0.64 | 32.62 | 25.01 | 1.62 | 0.98 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 6.06 | 0.00 | -7.27 | 2.16 | -3.90 |

Forward fill: mean absolute difference 3.55 pp, correlation 0.13, sign agreement 61%.

### September 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 0.91 | 0.95 | 0.84 | 1.44 | 0.53 |
| 01112 | Flour of cereals | 0.360 | -0.18 | 1.51 | 1.15 | 2.42 | 2.60 |
| 01113 | Bread and bakery products | 3.387 | 0.55 | 1.06 | 1.08 | 1.25 | 0.70 |
| 01114 | Breakfast cereals | 0.028 | -0.51 | 0.57 | 0.82 | 1.92 | 2.43 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 3.92 | 2.79 | 3.58 | 2.39 | -1.53 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 4.08 | 0.98 | 1.09 | 1.12 | -2.96 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 0.74 | 1.11 | 0.88 | 1.61 | 0.87 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 3.61 | 3.23 | 3.11 | 1.25 | -2.36 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 3.84 | 1.99 | 1.88 | 2.54 | -1.30 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | -8.89 | -6.86 | -6.60 | -4.08 | 4.81 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 7.29 | 1.21 | 2.01 | 2.18 | -5.11 |
| 01141 | Raw and whole milk | 0.520 | 1.73 | 0.97 | 1.09 | 1.48 | -0.25 |
| 01142 | Skimmed milk | 0.056 | 1.39 | 2.34 | 1.47 | 0.41 | -0.98 |
| 01143 | Other milks and cream | 0.053 | 1.31 | 1.05 | 0.91 | 0.83 | -0.48 |
| 01145 | Cheese | 1.497 | 0.76 | 0.61 | 0.47 | 1.56 | 0.80 |
| 01146 | Yoghurt and similar products | 0.491 | 1.46 | -0.29 | -0.79 | 0.49 | -0.97 |
| 01147 | Milk-based desserts and beverages | 0.058 | -0.20 | 0.37 | 0.67 | 1.37 | 1.57 |
| 01148 | Eggs | 0.601 | 7.41 | 1.05 | 0.61 | 0.44 | -6.97 |
| 01151 | Vegetable oils | 0.996 | 1.65 | 1.03 | 1.09 | 1.40 | -0.25 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 0.18 | 1.45 | 1.42 | 1.74 | 1.56 |
| 01153 | Margarine | 0.073 | 12.23 | 5.60 | 5.79 | 4.57 | -7.66 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 23.31 | 0.80 | 1.03 | 1.59 | -21.72 |
| 01162 | Citrus fruits, fresh | 0.270 | -24.41 | 1.20 | 1.15 | 1.05 | 25.46 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -8.41 | -0.91 | -1.32 | -0.31 | 8.10 |
| 01164 | Berries, fresh | 0.056 | -3.52 | 0.35 | 1.00 | 1.19 | 4.71 |
| 01165 | Other fruits, fresh | 0.362 | -13.12 | -1.75 | -2.01 | -0.18 | 12.94 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 1.60 | 0.94 | 0.94 | 0.55 | -1.05 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 1.20 | 0.74 | 0.75 | 0.81 | -0.39 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 0.55 | -3.91 | -2.51 | -0.15 | -0.70 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | -3.83 | -0.41 | -0.22 | -0.18 | 3.65 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | -6.61 | 0.73 | 1.54 | 2.72 | 9.33 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | -17.62 | -0.96 | -1.16 | 0.44 | 18.06 |
| 01175 | Tubers | 0.352 | -11.78 | 2.79 | 1.78 | 1.69 | 13.47 |
| 01176 | Pulses | 0.217 | 1.82 | 0.59 | 0.57 | 0.98 | -0.84 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 1.45 | 0.40 | 0.55 | 1.22 | -0.23 |
| 01181 | Sugar | 0.354 | 1.92 | 0.57 | 0.65 | 2.71 | 0.79 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 1.12 | 0.86 | 0.86 | 1.31 | 0.19 |
| 01184 | Nut purées, nut butters and… | 0.064 | 2.07 | 0.47 | 0.29 | 0.78 | -1.29 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | -0.28 | 0.55 | 0.50 | 0.55 | 0.83 |
| 01186 | Ice, ice cream and sorbet | 0.213 | 1.59 | 0.79 | 0.62 | 0.54 | -1.05 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 2.49 | 1.29 | 1.10 | 1.45 | -1.04 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 5.84 | 2.86 | 2.34 | 3.11 | -2.73 |
| 01192 | Baby food | 0.088 | -0.21 | 1.77 | 2.17 | 2.27 | 2.48 |
| 01193 | Salt, condiments and sauces | 0.132 | 2.06 | 1.03 | 1.07 | 2.07 | 0.01 |
| 01194 | Spices, culinary herbs and… | 0.175 | 1.75 | 0.89 | 1.33 | 1.28 | -0.47 |
| 01199 | Other food products n.e.c.… | 0.069 | -0.09 | 0.48 | 0.64 | 1.76 | 1.85 |
| 01210 | Fruit and vegetable juices | 0.183 | 0.46 | 0.81 | 0.58 | 1.67 | 1.21 |
| 01220 | Coffee | 0.337 | 3.78 | 1.26 | 0.99 | 1.41 | -2.37 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 2.76 | 0.98 | 1.18 | 1.98 | -0.78 |

Forward fill: mean absolute difference 3.76 pp, correlation 0.39, sign agreement 76%.

### October 2026

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 2.25 | 3.22 | 2.91 | 2.61 | 0.36 |
| 01112 | Flour of cereals | 0.360 | 1.53 | 2.75 | 2.68 | 2.70 | 1.17 |
| 01113 | Bread and bakery products | 3.387 | 0.82 | 2.20 | 2.05 | 1.46 | 0.64 |
| 01114 | Breakfast cereals | 0.028 | 6.10 | 2.59 | 2.54 | 3.09 | -3.01 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 0.53 | 3.27 | 3.60 | 3.15 | 2.62 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | 2.07 | 0.14 | -0.28 | 0.60 | -1.47 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 1.40 | 1.92 | 1.84 | 2.51 | 1.11 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 3.33 | 0.05 | 0.70 | 0.02 | -3.31 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | 1.14 | 2.49 | 2.59 | 3.27 | 2.13 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | -0.98 | -3.35 | -3.82 | -3.29 | -2.31 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | 7.18 | 1.54 | 0.21 | 2.14 | -5.04 |
| 01141 | Raw and whole milk | 0.520 | 0.69 | 1.24 | 1.56 | 1.38 | 0.69 |
| 01142 | Skimmed milk | 0.056 | 0.89 | -0.38 | 0.85 | 0.69 | -0.20 |
| 01143 | Other milks and cream | 0.053 | 2.53 | 1.08 | 1.15 | 0.82 | -1.71 |
| 01145 | Cheese | 1.497 | 2.49 | 1.21 | 1.08 | 1.40 | -1.09 |
| 01146 | Yoghurt and similar products | 0.491 | 3.11 | 0.45 | 0.73 | 1.33 | -1.78 |
| 01147 | Milk-based desserts and beverages | 0.058 | 1.34 | 1.64 | 1.52 | 0.71 | -0.63 |
| 01148 | Eggs | 0.601 | 1.16 | 1.91 | 2.02 | 1.86 | 0.70 |
| 01151 | Vegetable oils | 0.996 | 1.63 | 1.69 | 1.72 | 1.85 | 0.22 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 1.49 | 0.49 | 0.48 | 1.01 | -0.48 |
| 01153 | Margarine | 0.073 | -0.72 | 3.57 | 3.54 | 0.58 | 1.30 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | 9.27 | 1.18 | -1.42 | 1.49 | -7.78 |
| 01162 | Citrus fruits, fresh | 0.270 | 0.12 | 1.71 | 1.33 | 1.44 | 1.32 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -5.73 | 1.97 | 0.73 | 0.30 | 6.03 |
| 01164 | Berries, fresh | 0.056 | -4.90 | 2.01 | 1.29 | 0.80 | 5.70 |
| 01165 | Other fruits, fresh | 0.362 | 27.82 | -2.52 | -4.06 | -1.54 | -29.36 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 2.97 | -1.11 | -1.30 | 1.03 | -1.94 |
| 01168 | Nuts, in shell or shelled… | 0.747 | -0.46 | -0.64 | -0.65 | 0.26 | 0.72 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 71.79 | 1.70 | 0.21 | 2.60 | -69.19 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | 26.77 | 9.14 | 10.73 | 5.98 | -20.79 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | 3.92 | 1.66 | 1.37 | 2.60 | -1.32 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | -0.74 | 0.01 | 0.02 | 1.53 | 2.27 |
| 01175 | Tubers | 0.352 | -1.01 | -0.09 | 0.01 | 1.72 | 2.73 |
| 01176 | Pulses | 0.217 | 3.48 | 1.70 | 1.59 | 2.41 | -1.07 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 3.94 | 3.70 | 3.61 | 3.04 | -0.90 |
| 01181 | Sugar | 0.354 | 2.52 | 3.38 | 3.66 | 1.74 | -0.78 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | 2.90 | 0.78 | 0.90 | 1.61 | -1.29 |
| 01184 | Nut purées, nut butters and… | 0.064 | 0.02 | 1.19 | 1.25 | 1.35 | 1.33 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | -1.44 | 0.71 | 0.89 | 1.85 | 3.29 |
| 01186 | Ice, ice cream and sorbet | 0.213 | -3.69 | -2.07 | -5.21 | -1.91 | 1.78 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | -0.09 | 2.18 | 2.05 | 2.00 | 2.09 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 1.63 | 2.59 | 2.11 | 3.64 | 2.01 |
| 01192 | Baby food | 0.088 | 7.69 | 2.91 | 3.53 | 2.95 | -4.74 |
| 01193 | Salt, condiments and sauces | 0.132 | 1.26 | 1.42 | 1.25 | 1.68 | 0.42 |
| 01194 | Spices, culinary herbs and… | 0.175 | 2.52 | 0.91 | 1.36 | 1.08 | -1.44 |
| 01199 | Other food products n.e.c.… | 0.069 | -0.16 | 2.09 | 2.17 | 1.46 | 1.62 |
| 01210 | Fruit and vegetable juices | 0.183 | 0.56 | 0.49 | 0.33 | 1.02 | 0.46 |
| 01220 | Coffee | 0.337 | 4.64 | 1.69 | 1.55 | 1.52 | -3.12 |
| 01230 | Tea and other plant products for infusion… | 0.705 | 4.35 | 1.68 | 1.98 | 2.57 | -1.78 |

Forward fill: mean absolute difference 4.27 pp, correlation 0.22, sign agreement 80%.

### November 2026 (web: 1–15 November only)

| Code | Subclass | Weight | TÜİK % | Team % | Raw % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Cereals | 0.467 | 1.01 | 2.12 | 2.18 | 2.34 | 1.33 |
| 01112 | Flour of cereals | 0.360 | 5.23 | 1.69 | 0.90 | 1.47 | -3.76 |
| 01113 | Bread and bakery products | 3.387 | 1.14 | 1.85 | 1.23 | 1.61 | 0.47 |
| 01114 | Breakfast cereals | 0.028 | 7.62 | 1.43 | 0.85 | 2.05 | -5.57 |
| 01115 | Macaroni, noodles, couscous and similar pasta… | 0.207 | 3.95 | 0.80 | -0.09 | 0.88 | -3.07 |
| 01122 | Meat, fresh, chilled or frozen | 3.672 | -1.29 | 0.16 | 0.96 | 1.08 | 2.37 |
| 01123 | Meat, dried, salted, in brine or smoked… | 0.611 | 0.07 | 0.17 | 0.79 | 1.49 | 1.42 |
| 01124 | Edible offal and other parts of slaughtered… | 0.083 | 9.33 | 2.60 | 2.40 | 3.33 | -6.00 |
| 01125 | Meat, edible offal and other parts of slaughtered… | 0.242 | -0.68 | 0.35 | 0.48 | 1.69 | 2.37 |
| 01131 | Fish, live, fresh, chilled or frozen | 0.341 | 8.27 | -0.80 | -0.59 | 0.27 | -8.00 |
| 01133 | Fish and seafood, preserved or processed… | 0.037 | -4.09 | -0.59 | -0.39 | 1.74 | 5.83 |
| 01141 | Raw and whole milk | 0.520 | 0.78 | 1.46 | 1.53 | 2.48 | 1.70 |
| 01142 | Skimmed milk | 0.056 | 2.03 | 1.29 | 1.72 | 2.01 | -0.02 |
| 01143 | Other milks and cream | 0.053 | 0.81 | 1.08 | 1.01 | 1.28 | 0.47 |
| 01145 | Cheese | 1.497 | 2.45 | 1.64 | 1.26 | 2.05 | -0.40 |
| 01146 | Yoghurt and similar products | 0.491 | 1.36 | 0.98 | 0.24 | 1.29 | -0.07 |
| 01147 | Milk-based desserts and beverages | 0.058 | 2.57 | 1.27 | 1.74 | 2.09 | -0.48 |
| 01148 | Eggs | 0.601 | 5.05 | 0.61 | 0.45 | 1.05 | -4.00 |
| 01151 | Vegetable oils | 0.996 | -1.93 | 0.22 | 0.71 | 0.95 | 2.88 |
| 01152 | Butter and other fats and oils derived from milk… | 0.333 | 3.18 | 1.98 | 1.48 | 2.08 | -1.10 |
| 01153 | Margarine | 0.073 | 1.65 | 3.42 | 2.86 | 3.94 | 2.29 |
| 01161 | Dates, figs and tropical fruits, fresh | 0.241 | -10.13 | 0.39 | -0.04 | 1.23 | 11.36 |
| 01162 | Citrus fruits, fresh | 0.270 | 19.81 | -1.75 | -0.70 | 0.30 | -19.51 |
| 01163 | Stone fruits and pome fruits… | 0.506 | -6.37 | -1.57 | -0.73 | -0.64 | 5.73 |
| 01164 | Berries, fresh | 0.056 | -7.80 | 2.22 | 1.64 | 1.17 | 8.97 |
| 01165 | Other fruits, fresh | 0.362 | 0.41 | 0.42 | -0.29 | -0.14 | -0.55 |
| 01167 | Dried fruit and dehydrated fruit | 0.111 | 0.09 | -0.91 | -1.15 | -0.73 | -0.82 |
| 01168 | Nuts, in shell or shelled… | 0.747 | 0.41 | 0.58 | 0.32 | 0.71 | 0.30 |
| 01171 | Leafy or stem vegetables, fresh… | 0.216 | 1.07 | 2.64 | 1.25 | 0.55 | -0.52 |
| 01172 | Vegetables cultivated for their fruit, fresh or chilled… | 1.331 | 19.88 | 4.03 | 2.72 | 2.04 | -17.84 |
| 01173 | Green leguminous vegetables, fresh or chilled… | 0.149 | 18.89 | 0.72 | 0.60 | 2.94 | -15.95 |
| 01174 | Other vegetables, fresh or chilled (… | 0.740 | 1.50 | 0.01 | -0.06 | 1.02 | -0.48 |
| 01175 | Tubers | 0.352 | 0.74 | 2.60 | 3.38 | 2.96 | 2.22 |
| 01176 | Pulses | 0.217 | 2.98 | 1.54 | 1.98 | 2.11 | -0.87 |
| 01179 | Preserved or processed vegetable products… | 0.439 | 2.86 | 1.92 | 2.01 | 3.16 | 0.30 |
| 01181 | Sugar | 0.354 | 7.78 | 2.70 | 2.77 | 5.38 | -2.40 |
| 01183 | Jams, fruit jellies, marmalades, fruit purée… | 0.288 | -0.76 | 0.21 | 0.45 | 1.95 | 2.71 |
| 01184 | Nut purées, nut butters and… | 0.064 | 2.17 | 0.62 | 0.82 | 1.77 | -0.40 |
| 01185 | Chocolate, cocoa and cocoa-based food products | 0.351 | 5.67 | 0.91 | 0.56 | 1.37 | -4.30 |
| 01186 | Ice, ice cream and sorbet | 0.213 | -0.67 | 0.35 | -1.35 | -0.55 | 0.12 |
| 01189 | Confectionery and desserts n.e.c.… | 0.255 | 8.94 | 1.30 | 1.10 | 2.18 | -6.76 |
| 01191 | Ready-made food (ready pizza, börek,… | 0.264 | 1.60 | 0.39 | 0.43 | 2.33 | 0.73 |
| 01192 | Baby food | 0.088 | 0.97 | 0.29 | 1.81 | 3.77 | 2.80 |
| 01193 | Salt, condiments and sauces | 0.132 | 1.62 | 0.59 | 1.21 | 2.04 | 0.42 |
| 01194 | Spices, culinary herbs and… | 0.175 | 5.71 | 2.44 | 2.27 | 1.86 | -3.85 |
| 01199 | Other food products n.e.c.… | 0.069 | 1.05 | -0.03 | 0.19 | 1.13 | 0.08 |
| 01210 | Fruit and vegetable juices | 0.183 | 1.03 | 1.64 | 1.88 | 3.19 | 2.16 |
| 01220 | Coffee | 0.337 | 0.50 | 1.81 | 1.81 | 3.42 | 2.92 |
| 01230 | Tea and other plant products for infusion… | 0.705 | -0.36 | 0.75 | 0.60 | 3.51 | 3.87 |

Forward fill: mean absolute difference 3.52 pp, correlation 0.19, sign agreement 80%.


---

## Appendix B. Model metrics in all scenarios (price level)

Full version of the tables in Section 4.6 for 5 scenarios × 2 variants (`reports/model_metrics.csv`). The garch and varima rows are computed on their own common days; persistence on the same days is in the `persist_obs@garch` / `persist_obs@varima` rows.

### Left as NaN · No filter

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 152,933 | 3,718 | 1.27 | 0.92 | 119.0 | 14,155 | 0.915 | -0.000 | 0.0066 |
| persistence | 152,933 | 3,718 | 1.27 | 0.92 | 119.0 | 14,155 | 0.915 | -0.000 | 0.0066 |
| arima | 152,933 | 3,718 | 1.64 | 1.30 | 125.4 | 15,715 | 0.906 | -0.110 | 0.0071 |
| sarima | 152,933 | 3,718 | 1.69 | 1.35 | 126.0 | 15,870 | 0.905 | -0.121 | 0.0073 |
| autoarima | 152,933 | 3,718 | 1.62 | 1.27 | 120.4 | 14,485 | 0.913 | -0.023 | 0.0072 |
| garch | 70,592 | 1,936 | 1.40 | 1.34 | 39.5 | 1,564 | 0.994 | -0.020 | 0.0059 |
| persist_obs@garch | 70,592 | 1,936 | 1.06 | 1.01 | 39.2 | 1,534 | 0.994 | -0.000 | 0.0056 |
| varima | 25,006 | 953 | 1.32 | 1.30 | 43.1 | 1,857 | 0.993 | -0.224 | 0.0064 |
| persist_obs@varima | 25,006 | 953 | 1.13 | 1.11 | 39.0 | 1,518 | 0.994 | -0.000 | 0.0058 |

### Left as NaN · Missing ≤ 90%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 163,745 | 3,974 | 1.79 | 0.92 | 115.2 | 13,275 | 0.918 | -0.000 | 0.0075 |
| persistence | 163,745 | 3,974 | 1.79 | 0.92 | 115.2 | 13,275 | 0.918 | -0.000 | 0.0075 |
| arima | 163,745 | 3,974 | 2.16 | 1.29 | 121.4 | 14,737 | 0.909 | -0.110 | 0.0080 |
| sarima | 163,745 | 3,974 | 2.22 | 1.35 | 122.1 | 14,905 | 0.908 | -0.123 | 0.0081 |
| autoarima | 163,745 | 3,974 | 2.13 | 1.26 | 116.6 | 13,587 | 0.916 | -0.023 | 0.0080 |
| garch | 76,127 | 2,075 | 2.32 | 1.33 | 39.5 | 1,562 | 0.994 | -0.024 | 0.0077 |
| persist_obs@garch | 76,127 | 2,075 | 2.22 | 1.00 | 39.1 | 1,525 | 0.994 | -0.000 | 0.0074 |
| varima | 26,802 | 1,019 | 1.30 | 1.27 | 41.9 | 1,753 | 0.993 | -0.221 | 0.0062 |
| persist_obs@varima | 26,802 | 1,019 | 1.11 | 1.09 | 37.9 | 1,435 | 0.995 | -0.000 | 0.0056 |

### Left as NaN · Missing ≤ 80%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 171,341 | 4,111 | 1.74 | 0.91 | 112.6 | 12,674 | 0.920 | -0.000 | 0.0073 |
| persistence | 171,341 | 4,111 | 1.74 | 0.91 | 112.6 | 12,674 | 0.920 | -0.000 | 0.0073 |
| arima | 171,341 | 4,111 | 2.11 | 1.28 | 118.6 | 14,068 | 0.912 | -0.110 | 0.0078 |
| sarima | 171,341 | 4,111 | 2.17 | 1.34 | 119.3 | 14,240 | 0.910 | -0.124 | 0.0079 |
| autoarima | 171,341 | 4,111 | 2.09 | 1.25 | 113.9 | 12,975 | 0.918 | -0.024 | 0.0079 |
| garch | 79,572 | 2,166 | 2.28 | 1.34 | 39.5 | 1,559 | 0.993 | -0.034 | 0.0075 |
| persist_obs@garch | 79,572 | 2,166 | 2.18 | 1.00 | 38.8 | 1,508 | 0.994 | -0.000 | 0.0072 |
| varima | 27,961 | 1,045 | 1.32 | 1.30 | 38.7 | 1,499 | 0.994 | -0.100 | 0.0062 |
| persist_obs@varima | 27,961 | 1,045 | 1.12 | 1.10 | 36.9 | 1,364 | 0.995 | -0.000 | 0.0056 |

### Left as NaN · Missing ≤ 75%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 173,222 | 4,121 | 1.73 | 0.91 | 112.0 | 12,538 | 0.921 | -0.000 | 0.0072 |
| persistence | 173,222 | 4,121 | 1.73 | 0.91 | 112.0 | 12,538 | 0.921 | -0.000 | 0.0072 |
| arima | 173,222 | 4,121 | 2.10 | 1.27 | 118.0 | 13,916 | 0.912 | -0.110 | 0.0078 |
| sarima | 173,222 | 4,121 | 2.15 | 1.33 | 118.7 | 14,087 | 0.911 | -0.124 | 0.0079 |
| autoarima | 173,222 | 4,121 | 2.07 | 1.24 | 113.3 | 12,835 | 0.919 | -0.024 | 0.0078 |
| garch | 80,610 | 2,183 | 2.26 | 1.33 | 39.2 | 1,540 | 0.993 | -0.034 | 0.0075 |
| persist_obs@garch | 80,610 | 2,183 | 2.15 | 1.00 | 38.6 | 1,490 | 0.994 | -0.000 | 0.0072 |
| varima | 28,412 | 1,059 | 1.31 | 1.29 | 38.5 | 1,483 | 0.994 | -0.103 | 0.0061 |
| persist_obs@varima | 28,412 | 1,059 | 1.12 | 1.09 | 36.7 | 1,345 | 0.995 | -0.000 | 0.0055 |

### Left as NaN · Missing ≤ 70%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 178,440 | 4,203 | 1.71 | 0.91 | 110.4 | 12,184 | 0.922 | -0.000 | 0.0071 |
| persistence | 178,440 | 4,203 | 1.71 | 0.91 | 110.4 | 12,184 | 0.922 | -0.000 | 0.0071 |
| arima | 178,440 | 4,203 | 2.07 | 1.27 | 116.3 | 13,522 | 0.913 | -0.110 | 0.0077 |
| sarima | 178,440 | 4,203 | 2.13 | 1.33 | 117.0 | 13,688 | 0.912 | -0.123 | 0.0078 |
| autoarima | 178,440 | 4,203 | 2.05 | 1.24 | 111.7 | 12,473 | 0.920 | -0.024 | 0.0077 |
| garch | 83,409 | 2,233 | 2.23 | 1.33 | 38.8 | 1,508 | 0.993 | -0.034 | 0.0073 |
| persist_obs@garch | 83,409 | 2,233 | 2.12 | 1.00 | 38.2 | 1,459 | 0.994 | -0.000 | 0.0070 |
| varima | 29,633 | 1,092 | 1.30 | 1.28 | 38.0 | 1,446 | 0.994 | -0.103 | 0.0060 |
| persist_obs@varima | 29,633 | 1,092 | 1.10 | 1.08 | 36.2 | 1,312 | 0.995 | -0.000 | 0.0054 |

### Filled with linear regression (lr imputed) · No filter

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 152,933 | 3,718 | 1.27 | 0.92 | 119.0 | 14,155 | 0.915 | -0.000 | 0.0066 |
| persistence | 152,933 | 3,718 | 4.24 | 1.63 | 267.4 | 71,514 | 0.571 | -4.052 | 0.0127 |
| arima | 152,933 | 3,718 | 4.96 | 2.32 | 267.6 | 71,592 | 0.571 | -4.058 | 0.0138 |
| sarima | 152,933 | 3,718 | 5.06 | 2.44 | 267.6 | 71,629 | 0.570 | -4.060 | 0.0140 |
| autoarima | 152,933 | 3,718 | 4.90 | 2.29 | 267.6 | 71,627 | 0.570 | -4.060 | 0.0135 |
| garch | 136,316 | 3,582 | 4.59 | 1.89 | 262.4 | 68,829 | 0.598 | -5.054 | 0.0135 |
| persist_obs@garch | 136,316 | 3,582 | 1.29 | 0.99 | 106.6 | 11,370 | 0.934 | -0.000 | 0.0070 |
| varima | 62,555 | 2,346 | 6.56 | 2.35 | 76.8 | 5,895 | 0.968 | -6.397 | 0.0112 |
| persist_obs@varima | 62,555 | 2,346 | 1.05 | 0.99 | 28.2 | 797 | 0.996 | -0.000 | 0.0043 |

### Filled with linear regression (lr imputed) · Missing ≤ 90%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 163,745 | 3,974 | 1.79 | 0.92 | 115.2 | 13,275 | 0.918 | -0.000 | 0.0075 |
| persistence | 163,745 | 3,974 | 5.53 | 1.63 | 258.6 | 66,867 | 0.588 | -4.037 | 0.0137 |
| arima | 163,745 | 3,974 | 6.25 | 2.32 | 258.7 | 66,941 | 0.588 | -4.043 | 0.0148 |
| sarima | 163,745 | 3,974 | 6.35 | 2.44 | 258.8 | 66,981 | 0.587 | -4.046 | 0.0150 |
| autoarima | 163,745 | 3,974 | 6.19 | 2.29 | 258.9 | 67,019 | 0.587 | -4.048 | 0.0145 |
| garch | 146,214 | 3,824 | 6.05 | 1.89 | 253.5 | 64,253 | 0.613 | -5.027 | 0.0147 |
| persist_obs@garch | 146,214 | 3,824 | 1.88 | 0.99 | 103.2 | 10,660 | 0.936 | -0.000 | 0.0080 |
| varima | 66,929 | 2,505 | 9.86 | 2.34 | 74.8 | 5,601 | 0.969 | -5.936 | 0.0131 |
| persist_obs@varima | 66,929 | 2,505 | 2.38 | 0.99 | 28.4 | 808 | 0.995 | -0.000 | 0.0059 |

### Filled with linear regression (lr imputed) · Missing ≤ 80%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 171,341 | 4,111 | 1.74 | 0.91 | 112.6 | 12,674 | 0.920 | -0.000 | 0.0073 |
| persistence | 171,341 | 4,111 | 5.34 | 1.61 | 252.5 | 63,766 | 0.599 | -4.031 | 0.0133 |
| arima | 171,341 | 4,111 | 6.05 | 2.29 | 252.6 | 63,802 | 0.599 | -4.034 | 0.0143 |
| sarima | 171,341 | 4,111 | 6.15 | 2.41 | 252.7 | 63,852 | 0.598 | -4.038 | 0.0146 |
| autoarima | 171,341 | 4,111 | 5.99 | 2.27 | 252.8 | 63,889 | 0.598 | -4.041 | 0.0141 |
| garch | 153,068 | 3,953 | 5.84 | 1.87 | 247.4 | 61,222 | 0.623 | -5.020 | 0.0143 |
| persist_obs@garch | 153,068 | 3,953 | 1.83 | 0.98 | 100.8 | 10,169 | 0.937 | -0.000 | 0.0078 |
| varima | 70,333 | 2,611 | 9.48 | 2.33 | 71.4 | 5,094 | 0.971 | -5.664 | 0.0127 |
| persist_obs@varima | 70,333 | 2,611 | 2.30 | 0.98 | 27.7 | 765 | 0.996 | -0.000 | 0.0058 |

### Filled with linear regression (lr imputed) · Missing ≤ 75%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 173,222 | 4,121 | 1.73 | 0.91 | 112.0 | 12,538 | 0.921 | -0.000 | 0.0072 |
| persistence | 173,222 | 4,121 | 5.29 | 1.60 | 251.2 | 63,078 | 0.600 | -4.031 | 0.0132 |
| arima | 173,222 | 4,121 | 6.00 | 2.28 | 251.2 | 63,114 | 0.600 | -4.034 | 0.0142 |
| sarima | 173,222 | 4,121 | 6.10 | 2.40 | 251.3 | 63,166 | 0.600 | -4.038 | 0.0144 |
| autoarima | 173,222 | 4,121 | 5.94 | 2.26 | 251.4 | 63,201 | 0.599 | -4.041 | 0.0140 |
| garch | 154,768 | 3,964 | 5.79 | 1.86 | 246.1 | 60,555 | 0.624 | -5.020 | 0.0141 |
| persist_obs@garch | 154,768 | 3,964 | 1.82 | 0.98 | 100.3 | 10,058 | 0.938 | -0.000 | 0.0078 |
| varima | 71,122 | 2,625 | 9.37 | 2.30 | 71.0 | 5,035 | 0.971 | -5.675 | 0.0125 |
| persist_obs@varima | 71,122 | 2,625 | 2.28 | 0.97 | 27.5 | 754 | 0.996 | -0.000 | 0.0057 |

### Filled with linear regression (lr imputed) · Missing ≤ 70%

| Model | Days | Products | MAPE % | sMAPE % | RMSE (TL) | MSE | R² level | R² change | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 178,440 | 4,203 | 1.71 | 0.91 | 110.4 | 12,184 | 0.922 | -0.000 | 0.0071 |
| persistence | 178,440 | 4,203 | 5.36 | 1.60 | 247.5 | 61,257 | 0.606 | -4.028 | 0.0132 |
| arima | 178,440 | 4,203 | 6.06 | 2.28 | 247.6 | 61,294 | 0.606 | -4.031 | 0.0142 |
| sarima | 178,440 | 4,203 | 6.16 | 2.40 | 247.7 | 61,344 | 0.606 | -4.035 | 0.0144 |
| autoarima | 178,440 | 4,203 | 6.01 | 2.26 | 247.7 | 61,377 | 0.606 | -4.037 | 0.0140 |
| garch | 159,567 | 4,044 | 5.86 | 1.86 | 242.4 | 58,760 | 0.631 | -5.014 | 0.0141 |
| persist_obs@garch | 159,567 | 4,044 | 1.79 | 0.97 | 98.8 | 9,771 | 0.939 | -0.000 | 0.0077 |
| varima | 73,550 | 2,687 | 9.55 | 2.29 | 70.0 | 4,896 | 0.971 | -5.552 | 0.0127 |
| persist_obs@varima | 73,550 | 2,687 | 2.23 | 0.96 | 27.3 | 747 | 0.996 | -0.000 | 0.0057 |

---

## Appendix C. Monthly results of all 13 groups, imputed daily indices (March – October 2026)

Source: `reports/index/paper_windows.csv` (run of 20 November, 20 draws; Sections 2.5 and 7.2). Monthly %, from the 1st of the month to the 1st of the next. *Observed:* gaps left unfilled. *Backcast share:* how much of the month's weight comes from filling before scraping started; months at 1.00 copy TÜİK and are not independent measurements.

### 01 Food

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | 1.42 | 1.30 | 0.18 … 2.37 | 1.80 | 2.22 | 0.31 | measured |
| Apr | 0.10 | 0.14 | 0.01 … 0.27 | 3.70 | 1.84 | 0.06 | measured |
| May | 1.17 | 1.24 | −0.13 … 2.27 | −0.48 | 1.26 | 0.06 | measured |
| Jun | −0.92 | −0.78 | −2.48 … 0.53 | 0.17 | – | 0.07 | measured |
| Jul | 4.74 | 0.40 | −1.42 … 2.26 | 1.61 | – | 0.07 | measured |
| Aug | 0.51 | 0.60 | −0.46 … 1.88 | 0.22 | – | 0.06 | measured |
| Sep | 1.97 | 1.98 | 1.89 … 2.08 | −0.20 | – | 0.05 | measured |
| Oct | 1.94 | 1.92 | 1.85 … 1.98 | 3.50 | – | 0.03 | measured |

### 02 Alcohol & tobacco

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 4.13 | 3.60 … 4.70 | 4.36 | – | 1.00 | backcast |
| Apr | – | 0.21 | −0.25 … 0.88 | 0.22 | – | 1.00 | backcast |
| May | – | 0.12 | −0.37 … 0.73 | −0.02 | – | 1.00 | backcast |
| Jun | – | 3.30 | 2.73 … 3.87 | 3.46 | – | 1.00 | backcast |
| Jul | – | 1.99 | 1.53 … 2.37 | 1.93 | – | 1.00 | backcast |
| Aug | – | 6.71 | 6.27 … 7.25 | 6.89 | – | 1.00 | backcast |
| Sep | – | 0.99 | 0.42 … 1.66 | 0.88 | – | 1.00 | backcast |
| Oct | – | 0.22 | −0.14 … 0.71 | 0.18 | – | 0.95 | backcast |

### 03 Clothing

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 4.93 | −2.91 … 11.45 | −2.10 | – | 0.49 | backcast |
| Apr | 2.22 | 1.99 | 1.48 … 2.65 | 8.94 | −1.34 | 0.12 | measured |
| May | −3.40 | −3.25 | −3.59 … −2.94 | 11.29 | −0.42 | 0.00 | measured |
| Jun | −16.15 | −6.60 | −12.39 … −1.18 | −0.18 | – | 0.00 | measured |
| Jul | −1.29 | −5.15 | −9.02 … −0.23 | −3.93 | – | 0.00 | measured |
| Aug | 8.04 | 3.71 | −0.01 … 8.41 | −3.54 | – | 0.00 | measured |
| Sep | 13.71 | 13.71 | 13.71 … 13.71 | 3.98 | – | 0.00 | measured |
| Oct | 13.68 | 13.68 | 13.68 … 13.68 | 12.58 | – | 0.00 | measured |

### 04 Housing

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | 0.83 | 0.88 | 0.53 … 1.20 | 1.91 | −1.59 | 0.17 | measured |
| Apr | 3.17 | 3.14 | 2.57 … 3.76 | 7.99 | 1.62 | 0.22 | measured |
| May | 3.84 | 3.84 | 2.97 … 4.82 | 2.28 | 2.06 | 0.31 | measured |
| Jun | 1.75 | 1.57 | 0.17 … 2.83 | 2.30 | – | 0.58 | backcast |
| Jul | −0.21 | −0.10 | −1.64 … 1.53 | 2.25 | – | 0.58 | backcast |
| Aug | 0.75 | 0.86 | −0.35 … 2.02 | 2.26 | – | 0.53 | backcast |
| Sep | 3.96 | 3.96 | 2.28 … 5.89 | 2.71 | – | 0.50 | measured |
| Oct | 0.94 | 1.06 | −0.23 … 3.19 | 2.84 | – | 0.42 | measured |

### 05 Furnishings

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 1.53 | 0.58 … 2.31 | 0.91 | – | 0.90 | backcast |
| Apr | 2.09 | 2.02 | 1.66 … 2.35 | 3.41 | 1.95 | 0.25 | measured |
| May | −0.07 | 0.12 | −0.15 … 0.66 | 1.99 | 0.42 | 0.00 | measured |
| Jun | 0.08 | 1.00 | −0.07 … 1.74 | 1.98 | – | 0.00 | measured |
| Jul | 0.04 | 0.46 | 0.01 … 1.27 | 1.70 | – | 0.00 | measured |
| Aug | 0.91 | 1.03 | 0.64 … 1.59 | 1.75 | – | 0.00 | measured |
| Sep | 2.69 | 2.76 | 2.66 … 3.13 | 1.83 | – | 0.00 | measured |
| Oct | 1.21 | 1.21 | 1.21 … 1.21 | 0.82 | – | 0.00 | measured |

### 06 Health

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 1.69 | −0.44 … 3.50 | 1.27 | – | 1.00 | backcast |
| Apr | – | 3.45 | 1.85 … 5.04 | 3.38 | – | 1.00 | backcast |
| May | – | 0.59 | −1.64 … 2.43 | 0.41 | – | 1.00 | backcast |
| Jun | – | 1.73 | 0.48 … 3.23 | 1.17 | – | 1.00 | backcast |
| Jul | 0.00 | 10.63 | 8.76 … 12.66 | 10.74 | – | 1.00 | backcast |
| Aug | 0.00 | 0.24 | −1.64 … 1.81 | 0.70 | – | 1.00 | backcast |
| Sep | 0.00 | 0.69 | −1.90 … 3.10 | 0.35 | – | 1.00 | backcast |
| Oct | 0.04 | 0.26 | −1.27 … 2.04 | 0.50 | – | 1.00 | backcast |

### 07 Transport

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 5.18 | 1.94 … 8.92 | 4.52 | – | 1.00 | backcast |
| Apr | – | 5.11 | 1.47 … 8.13 | 4.29 | – | 1.00 | backcast |
| May | – | 2.00 | −1.46 … 5.83 | 2.03 | – | 1.00 | backcast |
| Jun | – | −0.01 | −3.47 … 3.77 | −0.05 | – | 1.00 | backcast |
| Jul | – | 3.18 | −0.54 … 5.94 | 2.59 | – | 1.00 | backcast |
| Aug | – | 9.13 | 7.03 … 10.97 | 4.82 | – | 1.00 | backcast |
| Sep | 0.06 | 0.09 | −0.03 … 0.24 | 2.79 | – | 0.97 | backcast |
| Oct | 0.01 | 0.02 | −0.08 … 0.15 | 2.02 | – | 0.68 | backcast |

### 08 Communication

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 0.82 | −2.04 … 3.82 | 1.54 | – | 1.00 | backcast |
| Apr | – | 0.76 | −1.97 … 3.75 | 1.05 | – | 1.00 | backcast |
| May | – | 1.66 | 1.39 … 2.01 | 0.45 | – | 0.03 | backcast |
| Jun | 1.76 | 2.44 | −0.95 … 6.76 | 1.87 | – | 0.00 | measured |
| Jul | 2.11 | −0.21 | −6.59 … 3.65 | 2.04 | – | 0.00 | measured |
| Aug | −0.71 | 0.84 | −2.43 … 4.62 | 2.60 | – | 0.00 | measured |
| Sep | 3.69 | 3.69 | 3.69 … 3.69 | 2.16 | – | 0.00 | measured |
| Oct | −3.90 | −3.90 | −3.90 … −3.90 | 1.15 | – | 0.00 | measured |

### 09 Recreation & culture

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 3.95 | 3.20 … 4.90 | 3.80 | – | 1.00 | backcast |
| Apr | – | 2.24 | 0.47 … 3.77 | 2.31 | – | 1.00 | backcast |
| May | – | 0.74 | −0.17 … 1.65 | 1.17 | – | 1.00 | backcast |
| Jun | – | 0.79 | −0.48 … 1.87 | 1.00 | – | 1.00 | backcast |
| Jul | – | 1.16 | 0.05 … 2.89 | 1.24 | – | 1.00 | backcast |
| Aug | – | 0.68 | −0.23 … 1.76 | 1.87 | – | 1.00 | backcast |
| Sep | 2.77 | 2.56 | 1.48 … 3.30 | 0.72 | – | 0.97 | backcast |
| Oct | 0.95 | 0.85 | 0.04 … 1.68 | 0.33 | – | 0.80 | backcast |

### 10 Education

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 1.35 | −1.52 … 5.58 | 2.12 | – | 1.00 | backcast |
| Apr | – | 0.79 | −1.90 … 5.80 | 1.35 | – | 1.00 | backcast |
| May | – | 1.66 | −1.76 … 5.77 | 0.83 | – | 1.00 | backcast |
| Jun | – | 1.15 | −1.78 … 5.41 | 1.72 | – | 1.00 | backcast |
| Jul | – | 1.75 | −0.93 … 5.71 | 1.32 | – | 1.00 | backcast |
| Aug | – | 9.01 | 4.40 … 15.70 | 8.62 | – | 1.00 | backcast |
| Sep | – | 13.66 | 9.94 … 17.30 | 14.19 | – | 1.00 | backcast |
| Oct | – | 2.61 | 0.08 … 6.87 | 0.24 | – | 1.00 | backcast |

### 11 Restaurants & hotels

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 1.63 | −0.95 … 3.66 | 1.17 | – | 1.00 | backcast |
| Apr | – | 3.61 | 0.68 … 5.76 | 3.50 | – | 1.00 | backcast |
| May | – | 2.75 | −0.48 … 5.57 | 1.87 | – | 1.00 | backcast |
| Jun | – | 2.77 | −3.22 … 9.18 | 2.11 | – | 0.94 | backcast |
| Jul | – | 2.03 | −2.52 … 8.63 | 2.28 | – | 0.94 | backcast |
| Aug | – | 1.29 | −1.37 … 4.60 | 1.50 | – | 0.92 | backcast |
| Sep | −3.37 | −3.37 | −3.90 … −2.75 | 1.41 | – | 0.91 | backcast |
| Oct | −2.12 | −1.75 | −3.04 … −0.53 | 0.47 | – | 1.00 | backcast |

### 12 Insurance

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 3.02 | 2.32 … 3.98 | 2.86 | – | 1.00 | backcast |
| Apr | – | 1.14 | 0.64 … 1.83 | 1.13 | – | 1.00 | backcast |
| May | – | 0.53 | 0.14 … 0.94 | 0.49 | – | 1.00 | backcast |
| Jun | – | 1.20 | 0.67 … 1.68 | 1.06 | – | 1.00 | backcast |
| Jul | – | 0.98 | 0.63 … 1.51 | 1.01 | – | 1.00 | backcast |
| Aug | – | 0.13 | −0.35 … 0.92 | 0.05 | – | 1.00 | backcast |
| Sep | – | 3.28 | 2.88 … 3.75 | 3.40 | – | 1.00 | backcast |
| Oct | – | 0.29 | −0.06 … 0.58 | 0.59 | – | 1.00 | backcast |

### 13 Personal care

| Month | Observed | Imputed mean | 90% band | TÜİK | Paper | Backcast share | Status |
|---|---:|---:|---|---:|---:|---:|---|
| Mar | – | 1.65 | −2.62 … 7.71 | 0.15 | – | 1.00 | backcast |
| Apr | – | 3.58 | −1.88 … 13.47 | 2.21 | – | 1.00 | backcast |
| May | 1.73 | 1.23 | −4.64 … 2.48 | 0.51 | −0.69 | 0.00 | measured |
| Jun | 1.61 | 1.56 | 0.63 … 2.22 | 1.04 | – | 0.00 | measured |
| Jul | −23.54 | −13.64 | −14.18 … −12.79 | 1.11 | – | 0.00 | measured |
| Aug | −3.40 | −2.69 | −3.00 … −2.38 | 2.39 | – | 0.00 | measured |
| Sep | 1.13 | 1.13 | 1.13 … 1.13 | 1.08 | – | 0.00 | measured |
| Oct | 19.04 | 19.04 | 19.04 … 19.04 | 0.32 | – | 0.00 | measured |
