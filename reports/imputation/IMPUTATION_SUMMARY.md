# Imputation summary: 2026-01-01 → 2026-11-15

Goal: a complete daily price panel (every product, all 13 categories, every retailer folder) for the whole window, so that all groups can train and evaluate on the same data.

Source data: `urazkagangunes/InflationResearchStudy` (`InflationItems/Datas`). Real scraped data in this repo is thin before late February 2026, and many categories only start in late October.

## Method (two steps)

1. **Wayback Machine.** For retailers with archived product pages, the archived pages are fetched only for days on which that retailer has no scraped data. A price is extracted (JSON-LD / meta price tags) and kept only if the product name matches an existing product exactly (normalized, precision first). Matched prices are treated as observed.
2. **Linear regression per product.** For each product, price ~ date, fitted on its observed days (scraped + Wayback). Gaps between observations are interpolated, days before/after the first/last observation are extrapolated. Predictions are clipped to [0.5 × min observed, 2 × max observed]. Products with a single observation get a constant fill.

Every row carries a flag: 0 scraped, 1 interpolated, 2 extrapolated backwards, 3 extrapolated forwards, 4 Wayback.

## Coverage

- Panel: 1,341,429 products, about 48.3M product-day rows, 422 retailer folders. 1,074 files were excluded (829 CSVs without a date in the filename, 183 empty/unreadable, 62 without name/price columns).
- Wayback: 207 retailer hosts probed, 70 with price-bearing archived pages. About 11.9k captures were fetched and 3,789 product-days matched products exactly. This is negligible compared with the panel (about 0.01% of rows), so Wayback does not change the picture.

## Share of imputed data

Charts: `imputed_share_by_month.png` (unweighted, share of product-days) and `weighted_share_by_month.png` (weighted by the 2026 TÜFE COICOP basket, using each product's `sub_category_number` rolled up to 4-digit COICOP; 98% of basket weight has data).

Imputed share of basket weight per month (retailer-equal inside each sub-category):

| Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov (1–15) |
|---|---|---|---|---|---|---|---|---|---|---|
| 97% | 95% | 81% | 83% | 84% | 96% | 96% | 88% | 91% | 66% | 32% |

## Caveats

- **June and July are almost entirely imputed.** The upstream repo has far fewer scraped files in those months (about 630 and 555 files, versus about 2,350 in May and 1,330 in August). Most scrapers have almost no scraped days in June–July, not only Gürmar.
- January–February are 95–97% imputed, and in practice almost all of that is backwards extrapolation from later data.
- Gürmar's May–August outage window contains pagination-bug rows that were not removed from the "observed" data.
- About 23% of product-days have no usable sub-category code (mostly "0" in clothing and furnishings) and are excluded from the weighted chart.
- Products are matched across days by lower-cased name, so renamed products split into separate series.
- Price-change days inside long gaps are not recoverable by regression. Another group member's backtest (`docs/backfill_test.md`) found that moving prices with the official food CPI beats a per-product trend for backward fill. It was not applied here.

## Files

- Code: `src/imputation/` (`build_panel.py`, `impute.py`, `wayback_cdx.py`, `wayback_extract.py`, `wayback_validate.py`, `plot_imputed_share.py`, `weighted_share.py`)
- Imputed data: `data/processed/imputed/<category>/<source>.parquet` (product_key, date, price, flag)
- Monthly counts: `data/processed/imputation_counts.csv`
- Reports: `reports/imputation/` (charts and CSVs)

## Wayback accuracy on days where scraped prices also exist

Pending: a sample of archived captures from days with scraped prices is being compared with the scraped price. Results go to `wayback_accuracy_summary.txt` and `wayback_accuracy.csv`.
