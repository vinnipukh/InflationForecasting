# On which days do supermarket prices change?

Analysis of daily scraped prices from 16 Turkish supermarkets (upstream repo
[InflationResearchStudy](https://github.com/urazkagangunes/InflationResearchStudy), data up to 6 Oct 2026).

## Summary

1. **There is no shared price-change calendar.** The rule from the Gürmar pilot (1st, 14th, 15th, 16th of the month
   plus holidays) selects 19 % of days and catches 20 % of price changes in the other chains, no better than random.
2. **The chain type decides.** Weekly-flyer chains change prices on fixed weekdays (A101, Migros, Kale, Macrocenter,
   Arden); start-of-month chains on the 1st (Gürmar, Kim, Cagri). Mixing both kinds of rule is worse than either.
3. **Day-of-month peaks do not carry forward.** The four busiest days of the month in training are no better than
   random in the next month (lift 0.99). Weekday rules do carry forward.
4. **Sunday should never be a target day:** 14 % of days, 6.6 % of changes (under 1.4 % in 5 of 16 chains).
5. **Persistence test** (rule chosen on Feb–Jun, frozen, scored on Aug–Oct): A101 (Saturday, + Wednesday gives 96 %)
   and Migros (Thursday, + Wednesday and Friday gives 81 %) clearly reach the 50 % coverage goal. Gürmar's
   start-of-month rule is borderline (54 %), Kim and Macrocenter only with about a third of all days, Hapeloglu
   never. Seven and a half months of data cannot show whether a rule holds for a full year.

## Definitions

- **Regular price:** the shelf price with sales filtered out. A drop larger than 0.5 % counts as a sale for up to
  35 days, after that it becomes the new regular price.
- **Change:** the regular price moved by more than 0.5 % from the previous day; both days must be observed, and the
  size of the move does not matter. Rates are changes divided by comparable products.
- **Product identity:** the case-folded product name in every store (most have no product ID). For Gürmar this
  reproduces the ID-based rates (1st: 8.6 % vs 9.3 %; 30th: 0.04 % vs 0.04 %).
- **Target days:** the days a forecasting model would be asked to run on; any rule that maps a date to yes/no.

## When do chains change prices?

![Store × day heatmap](../reports/target_days/heatmap_store_day.png)

| Chain | Days | Mean rate % | 1st % | Busiest days of month (rate %) | Weekday |
|---|---|---|---|---|---|
| A101 | 95 | 0.67 | 0.9 | 9: 2.1 · 23: 1.8 · 18: 1.4 | Sat 2.4 · Wed 1.6, others ≤ 0.4 |
| Arden | 88 | 0.58 | 0.6 | 5: 3.4 · 6: 2.7 · 9: 2.4 | Tue 1.3 |
| Basdas | 84 | 1.29 | 0.8 | 2: 5.8 · 25: 3.1 · 17: 3.1 | Wed 2.1 · Mon 2.0 · Sun 0.0 |
| CarrefourSA | 74 | 1.56 | 3.3 | 26: 6.3 · 21: 5.9 · 9: 3.8 | Thu 2.7 |
| Cagri | 34 | 1.91 | 7.0 | 1: 7.0 · 17: 5.7 · 20: 4.8 | Fri 3.5 · Sun 0.0 |
| Gürmar | 112 | 0.95 | 8.6 | 1: 8.6 · 16: 2.6 · 15: 1.5 | Tue 1.9 |
| Hapeloglu | 131 | 0.83 | 0.7 | 3: 2.0 · 15: 1.4 · 24: 1.4 | flat |
| Kale | 105 | 0.86 | 1.2 | 5: 2.0 · 6: 1.7 · 3: 1.7 | Fri 1.6 |
| Kim | 114 | 1.50 | 8.5 | 1: 8.5 · 20: 2.8 · 18: 2.6 | Thu 2.2 |
| Macrocenter | 90 | 1.15 | 3.4 | 1: 3.4 · 27: 3.2 · 8: 2.4 | Thu 2.6 |
| Marketzade | 141 | 1.97 | 0.4 | 23: 20.5 · 3: 14.0 · 10: 4.8 | Mon 5.1 · Thu 4.1 |
| Migros | 126 | 1.47 | 2.2 | 20: 5.8 · 24: 4.0 · 26: 3.9 | **Thu 4.9** |

- The start-of-month effect varies a lot from month to month: Gürmar's 1st holds 5 % of the month's changes in April
  and 49 % in September; Kim's 0 % in May and 79 % in October. Many chains raise prices together at the start of
  September and October.
- Marketzade's peaks are one-off store-wide price hikes (23 March: 2,098 products, 97 % increases; 3 September:
  2,369 products, 99 % increases). None reverted within 90 days, so they are not sales, and no calendar predicts them.
- Most changes are increases (64–92 % by chain); 1–32 % revert to the old price within 90 days.
- Each day of the month is seen only 2–7 times per chain, so single-day peaks are noisy (Gürmar's 1st: 8.6 %, 90 %
  bootstrap interval 2.5–14.9 %, n = 4).

## Which selection method catches the most changes?

Rolling origin: every 1st of the month is an origin (April, May, June, August, September, October). A rule is chosen
using only data before the origin and scored on that month, over 16 chains with at least 30 days.

| Method | Days selected | Changes caught | Persistence error caught |
|---|---|---|---|
| every day | 100 % | 100 % | 100 % |
| **per-chain best rule** (best past excess coverage) | **18.5 %** | **28.4 %** | **26.5 %** |
| top 2 weekdays in training | 28.6 % | 37.8 % | 37.3 % |
| top 1 weekday | 14.9 % | 22.2 % | 19.5 % |
| Gürmar pilot rule (1/14/15/16 + holidays) | 18.9 % | 19.8 % | 22.6 % |
| 1/15/last day + holidays | 16.7 % | 18.0 % | 22.7 % |
| top 4 days of month in training | 13.9 % | 13.7 % | 11.1 % |
| 1st of the month only | 4.4 % | 8.3 % | 12.7 % |
| learned day-level gate (LightGBM) | 16.5 % | 12.3 % | 15.4 % |

The learned gate loses to simple calendar rules: about 900 chain-days are too few to learn from. Holidays add nothing.

## Do the rules hold 3–5 months later?

Goal: at least 50 % of changes caught for at least a year. With 7.5 months of data the longest honest test is to
choose a rule on Feb–Jun, freeze it and score it on Aug–Oct (35 days). Kale, Arden and Marketzade are left out
(small chains; Marketzade's peaks are one-off hikes).

Share of changes caught at the same day budget, weekday rule vs day-of-month rule:

| Chain | 4 days/month | 9 | 13 | 17 | Type |
|---|---|---|---|---|---|
| A101 | **56 %** vs 0 % | **96 %** vs 6 % | **96 %** vs 18 % | **98 %** vs 39 % | weekly |
| Migros | **62 %** vs 7 % | **71 %** vs 19 % | **81 %** vs 26 % | **85 %** vs 30 % | weekly |
| Macrocenter | **15 %** vs 5 % | **56 %** vs 31 % | **67 %** vs 36 % | **77 %** vs 49 % | weekly |
| Gürmar | 1 % vs **51 %** | 16 % vs **63 %** | 24 % vs **65 %** | 34 % vs **75 %** | monthly |
| Kim | 8 % vs **38 %** | 21 % vs **47 %** | 34 % vs **51 %** | **70 %** vs 67 % | monthly |
| Hapeloglu | 7 % vs **25 %** | 25 % vs **38 %** | 43 % vs **54 %** | 50 % vs **60 %** | unclear, both weak |

Result per chain, with 15–30 % of days:

| Chain | Rule | Days/month | Test coverage | Evidence |
|---|---|---|---|---|
| A101 | Saturday (+ Wednesday) | 4.3 (8.7) | 56 % (96 %) | strong: weekly repeat, same day in both selections |
| Migros | Thursday (+ Wednesday, Friday) | 4.3 (13) | 62 % (81 %) | strong; May is weak |
| Gürmar | 1st, 3rd, 16th (and 7th, 8th, 31st) | 5–6 | 54 % | medium: only two month starts in the test |
| Kim | days of month incl. 1st + its own yesterday | ~10 | 58 % | weak |
| Macrocenter | Thursday + Friday | 8.7 | 56 % | weak: weekday choice changed once |
| Hapeloglu | none | – | 50 % needs ~45 % of days | fails |

A trigger ("yesterday's change rate in the own store or among competitors was above the 90th training percentile")
adds coverage only in proportion to the days it adds, not predictive power: bulk changes happen on the same day,
not the next.

## Literature

No published work forecasts prices only on selected days. Closest:

- **Statistical offices:** the UK ONS collects CPI prices on one index day per month, undisclosed in advance so that
  retailers cannot adjust prices to it.
- **Weekly promotion cycles:** Coles, Woolworths, Kroger, Safeway and Albertsons start weekly promotions on
  Wednesday, a plausible mechanism for the weekday rules at A101 and Migros.
- **Cavallo (2018), scraped daily prices in 5 countries** ([NBER w21490](https://www.nber.org/papers/w21490)): change
  probability rises 40–90 days after the last change and competing products change on the same day; timing is
  modelled with product-level duration and synchronisation, not a calendar.
- **Turkish firm survey** ([Developing Economies, 2008](https://avesis.gazi.edu.tr/yayin/795282b7-3a6f-4f3d-bd12-47fb913b19bd/price-setting-behavior-in-turkish-industries-evidence-from-survey-data)):
  the median firm reviews prices monthly and changes them four times a year; mostly time-dependent, state-dependent
  after large shocks.
- **Persistence caveat:** change frequency rises with inflation
  ([RBA RDP 2026-02](https://www.rba.gov.au/publications/rdp/2026/2026-02/)) and differences between products shrink
  ([Alvarez et al., QJE 2019](https://ideas.repec.org/a/oup/qjecon/v134y2019i1p451-505..html)), so calendar
  concentration depends on the inflation regime.

## Limitations

- 2–6 origins per chain and 2–7 observations per day of month: percentages are rough, intervals wide.
- Most chains have no data in June–July. The October origin covers only 1–6 October (includes the 1st, which favours
  start-of-month rules).
- The long-horizon test is a single split of 35 days; month-start rules rest on two month starts (1 Sep, 1 Oct).
  Annual effects (January price rises, July wage adjustments) were never observed.
- Product identity by name: a renamed product breaks its series (a change is lost, no false change appears).
- Whether the A101 Saturday and Migros Thursday rules coincide with flyer or promotion days has not been checked.

## Data notes

- Gürmar's scraper had a pagination failure from 6 May to 17 Aug 2026: about 5,100 rows a day but only 275 distinct
  products repeated about 19 times. This period is excluded; Gürmar's `product-id` exists only from 7 May.
- `kalemarketleri_prices_2026-08-25.csv` in the Marketzade folder is Kale's file (93 % of the names are Kale's); it
  is reassigned in `stores.MISFILED`.
- Migros has about 3,000 products from 11 August (about 12,600 before); Arden 400–2,000 a day from late September.
  Rates use only products observed on both days. The cause should be asked of the upstream authors.
- Only Gürmar is scraped throughout; most chains stop in early June and were re-scraped 11 Aug – 7 Sep and
  23 Sep – 6 Oct. `sok_market` files cannot be parsed and are skipped.
- Most files have only `product_name, price` (no ID, category or URL); price formats differ (`₺295,00`,
  `2.499,00 TL`, `34,99 ₺`, Gürmar per-kg strings), as do headers and filename dates.
- Upstream code issues: COICOP 12/13 labels follow the pre-2018 numbering in `gurmar_tuik_config.py`; unknown
  categories silently map to food; `_CrossStore` and `Final_Reports` contain unremoved outliers (average price
  around 7.3 M).
- Paper note: Sec. V attributes the June contraction to "the early stage of June data collection"; for Gürmar it is
  the pagination failure above.

## Reproduce

```bash
uv run python -m src.target_days.stores        # raw data → data/processed/all_stores_*.parquet
uv run python -m src.target_days.evaluate      # chain × day rates, rule comparison → reports/target_days/
uv run python -m src.target_days.long_horizon  # Feb–Jun → Aug–Oct test, weekly vs monthly, trigger
```
