# Filling the June–July 2026 Scraping Gap in the Daily Price Indices

**Project:** Inflation Forecasting, web-scraped CPI for Türkiye (Özyeğin University)
**Date:** 20 November 2026
**Status:** method and code complete; the full run over all categories is in progress (results section to follow)

---

## 1. Problem

We build daily price indices from prices scraped every day from Turkish retailers' websites, one index for each
TÜİK main expenditure group (COICOP 2018, 13 groups). Between **3 June and 11 August 2026 (71 days)** most scrapers
were not running. In food, for example, 11 chains were scraped in May, 4 in June, **1 in July** (Gurmar) and 13 in
August.

Until now these days were simply dropped (set to missing). This has three costs:

- The models that need an unbroken series (GARCH volatility, VAR lead–lag) can only use the 86 days after the gap.
- Back-tests skip every window that touches the gap.
- The June and July monthly inflation figures come from a single store.

## 2. How each category is affected

Number of stores scraped per month (May / Jun / Jul / Aug):

| Group | Categories | Situation | Treatment |
|---|---|---|---|
| A: real gap | 01 Food (11/4/1/13), 03 Clothing (10/4/1/8), 08 Communication (7/3/1/4) | many stores before and after, almost none during | full imputation |
| B: sparse gap | 06 Health (no data Jun–Sep), 11 Restaurants (1/1/0/1) | no store has linked prices on both sides | imputation from official data only, flagged *low confidence* |
| C: no gap | 04 Housing (14/14/13/15), 05 Furnishings, 13 Personal care | scraped through the summer | only short gaps within individual stores |
| D: started later | 02 Alcohol & tobacco, 07 Transport, 09 Recreation, 10 Education, 12 Insurance | data begins in August–October | nothing to fill; no backcasting |

Group D is deliberately **not** backcast. Filling months that were never scraped would copy the official numbers into
our index, and our index would then no longer be an independent measure.

## 3. Options considered

**Option 1: recover the missing prices from web archives (Wayback Machine).** Rejected as the main method:

- The retailers' sites load prices with JavaScript from internal APIs, and archive snapshots usually store the page
  without the prices.
- Snapshots are rare and fall on random dates and pages.
- Our index compares the same products over time and needs at least 30 matched products per comparison. Archived
  pages cannot provide that daily for 20+ chains.

At best an archive yields one to three extra price points per chain, which is useful as a check but cannot fill a
daily series.

**Option 2: statistical imputation, constrained by official inflation.** This is what we chose. The key idea is to
link each store's last prices before the gap directly to its first prices after it (same products, matched by
name). That tells us how much the store's prices changed across the gap, and what is left to fill is only the
day-by-day path between those two points. (§7 explains why this link is currently missing for the large chains.)

## 4. Method

For every store and every gap in its data, the daily log price change on gap day *t* is drawn as

  **r_t = f_t + c + u_t**

| Term | Meaning | Source |
|---|---|---|
| f_t | official monthly inflation of the category, spread evenly over the days of that month | TÜİK CPI bulletins (Table 1 below) |
| u_t | a realistic daily price change: a randomly chosen real day-to-day change of **the same store on the same weekday**, minus that store's average change | the store's own observed data |
| c | a constant chosen so that the total over the gap equals the store's measured June→August change **exactly** | our index |

Why it is built this way:

- **The level is right:** each store ends the gap exactly where its real August prices are.
- **The shape follows official data:** for clothing, for example, TÜİK shows −0.18 % in June and −3.93 % in July
  (summer sales), so the imputed path falls more in July.
- **The noise is realistic:** retailers change prices on fixed weekdays (A101 and Migros weekly, others on the 1st of
  the month; see `docs/analysis.md`). Resampling each store's own same-weekday changes keeps that pattern and the
  real size of price jumps.
- **A straight line would mislead the models.** Joining the two ends with a line (the old method for short gaps)
  removes all daily variation. That understates volatility (biasing GARCH) and creates false autocorrelation
  (biasing ARIMA order selection).

**Uncertainty (multiple imputation).** We generate **20 independent draws** of the filled data and fit every
forecasting model on each draw. The results are combined with Rubin's rules: the point estimate is the average over
draws, and the variance is the average within-draw variance plus the between-draw variance. The forecast intervals
then honestly include the uncertainty about the missing days.

**Combining stores.** The filled store series are combined with the existing weights based on each chain's number of
branches, exactly as for observed days. Days with no linked store at all (Group B) are filled at the category level
from f_t plus noise and marked low-confidence.

**Rules that keep it honest:**

- No store is extended before its first or after its last observation.
- Imputed days are used for model fitting only, **never for scoring forecasts**.
- The original series with gaps masked remains the default, so earlier results stay reproducible.

## 5. Official benchmark data

**Table 1.** TÜİK CPI, month-on-month change (%), 2026 (2025 = 100, COICOP 2018):

| Group | Jun | Jul | Aug | Sep | Oct |
|---|---:|---:|---:|---:|---:|
| 01 Food & non-alcoholic beverages | 0.17 | 1.61 | 0.22 | −0.20 | 3.50 |
| 02 Alcoholic beverages & tobacco | 3.46 | 1.93 | 6.89 | 0.88 | 0.18 |
| 03 Clothing & footwear | −0.18 | −3.93 | −3.54 | 3.98 | 12.58 |
| 04 Housing, water, electricity, gas | 2.30 | 2.25 | 2.26 | 2.71 | 2.84 |
| 05 Furnishings & household equipment | 1.98 | 1.70 | 1.75 | 1.83 | 0.82 |
| 06 Health | 1.17 | 10.74 | 0.70 | 0.35 | 0.50 |
| 07 Transport | −0.05 | 2.59 | 4.82 | 2.79 | 2.02 |
| 08 Information & communication | 1.87 | 2.04 | 2.60 | 2.16 | 1.15 |
| 09 Recreation & culture | 1.00 | 1.24 | 1.87 | 0.72 | 0.33 |
| 10 Education | 1.72 | 1.32 | 8.62 | 14.19 | 0.24 |
| 11 Restaurants & accommodation | 2.11 | 2.28 | 1.50 | 1.41 | 0.47 |
| 12 Insurance & financial services | 1.06 | 1.01 | 0.05 | 3.40 | 0.59 |
| 13 Personal care & misc. | 1.04 | 1.11 | 2.39 | 1.08 | 0.32 |
| **Headline CPI** | **0.99** | **1.78** | **1.84** | **1.84** | **2.58** |

The values were taken from the monthly bulletins and cross-checked between at least two sources. The 13 groups,
weighted by TÜİK's 2026 basket weights, reproduce the headline rate to within 0.15 percentage points every month.
Stored in `src/forecasting/tuik_cpi_division_mom.csv`, with the source of each month.

## 6. Validation plan

1. **Reproducibility.** With imputation switched off, the new code must give the same food index as before.
   ✅ Passed: the maximum difference is 0.0 on every output.
2. **Hold-out test.** Take a period we did observe (September–October), delete it, impute it, and compare with the
   truth on:
   - the cumulative change;
   - the variance of daily changes (target ratio ≈ 1; a straight line gives far less);
   - autocorrelation at lags 1 and 7;
   - the share of true values inside the 90 % band of the 20 draws.

   The test is run against the straight-line method as a baseline.
3. **Constraint check.** In every draw, each store's total change across the gap equals its measured change.

## 7. First result (food) and what it revealed

The first imputation run on food (20 draws) reduced the number of days with fewer than 3 stores from **72 to 2**.
It also exposed a limitation of the current index:

- **Only 3 of the 13 food stores active around the gap are linked across it:** Gurmar (scraped throughout),
  Hapeloglu and Marketzade.
- **The large chains (A101, Migros, Arden, Kale) are not linked.** The index chains each store month to month
  through its first scrape day of each month. For these chains the May anchor (early May) and the August anchor
  (mid-August) are more than 100 days apart, so the link is not attempted and the store starts a new segment.
- The same break exists in the **published** index, so its level across June–July rests on the few linked stores,
  mostly Gurmar.

**Fix (next step):** link the *last* scrape before the gap (late May / early June) directly to the *first* scrape
after it (mid-August). That is about 72 days, well inside the limit. The big chains then get a measured change across
the gap, and the imputation can distribute it.

Until then, the food result is preliminary:

| Month | Old index (gap masked), m/m % | Imputed (mean of 20 draws), m/m % | TÜİK official, m/m % |
|---|---:|---:|---:|
| June | −0.92 | −0.91 | 0.17 |
| July | 4.74 | 3.57 | 1.61 |
| August | 0.51 | 0.42 | 0.22 |

## 8. Status and next steps

| Step | Status |
|---|---|
| Official monthly benchmarks, all 13 groups (Jun–Oct) | done |
| Index builder generalized from food to all categories | done, food verified identical |
| Imputation code (`src/forecasting/impute.py`) | done; food run complete (preliminary, see §7) |
| Link large chains directly across the gap (§7) | next, most important |
| Building the indices and imputing the other categories | running |
| Hold-out validation (§6.2) | next |
| Forecasting models re-estimated on the 20 imputed draws, results combined | next |
| Masked vs. imputed comparison (ARIMA order, GARCH, VAR, 30-day forecast) | next |

## 9. Limitations

- Inside the gap, the daily path depends on the official monthly figures; only the start and end levels come from
  our own data. The imputed days therefore add no independent information about June–July, and that is why they are
  excluded from forecast evaluation.
- Group B categories (health, restaurants) have no linked store across the gap, so their level across the gap
  rests on official data alone.
- Monthly official rates are spread evenly within each month. Changes inside the month, for example a tax change on
  a specific day, are represented only through the resampled store noise.
