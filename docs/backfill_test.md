# Filling the January gap: Wayback Machine vs. regression only

## Question

The scrapers started between 2026-02-17 and 2026-03-13, depending on the store. For the weeks between
2026-01-01 and each start date there are no prices. There are two ways to fill them:

- **Regression only.** Run a model backwards from each product's first scraped price.
- **Wayback + regression.** Use real prices from archived product pages wherever the Wayback Machine has one,
  and use the regression for the rest.

Collecting from Wayback means downloading and parsing archived pages for ~20 store websites, which is real work.
The test measures how much it gains over regression alone.

## Method

The true prices in the January gap are unknown, so the gap is recreated where they are known:

1. For each store, hide its **first 48 days** of scraped prices, the same length as the real gap.
2. Fill the hidden days using only what would be available in the real gap: the store's prices *after* the window,
   daily USD/TRY, TÜİK's monthly CPI, and Wayback captures inside the window.
3. Compare the filled prices with the hidden true prices.

| Method | How the hidden days are filled |
|---|---|
| A0 carry back | Each product's first price after the window, repeated backwards (baseline) |
| A1 trend + FX | Δlog price = α·days + γ·Δlog USD/TRY, fitted per store, run backwards |
| A2 food CPI | Prices move with TÜİK's food CPI one-to-one (nothing fitted) |
| A3 trend + food CPI | Δlog price = α·days + β·Δlog food CPI, fitted per store |
| B Wayback | The true price on days Wayback captured the product page; log-linear in between; A2 before the first capture |
| Bg Wayback, real-gap density | As B, but with as many captured products as Wayback holds in the store's **real** gap |

B assumes every captured page is parsed correctly, so it is a **best case** for Wayback.

The backtest covers the 12 stores with enough scraped days (75,291 products). The Wayback capture list is complete
for all 21 food store websites. Monthly CPI changes (general and food, Dec 2025 – Oct 2026) come from the Ministry
of Treasury and Finance's monthly CPI notes, which republish TURKSTAT data, and are saved in
`data/raw/cpi/cpi_monthly_hmb.csv`. Code: `src/backfill_test/` (`wayback_match.py` matches captures to products,
`backtest.py` runs the test).

## Results

**How much of the real gap can Wayback fill?**

| | |
|---|---|
| Products with at least one Wayback capture in the real gap | **11.8 %** (15,060 of 127,387) |
| Product-days covered | **0.2 %** |
| Captures per covered product | **≈ 1** |

Coverage varies a lot by store. BizimMarket has 70 %, HappyCenter 38 %, Şok 32 %, Başkent 30 %, Sarıyer 25 %,
Ideal 25 %, and Cagri, CarrefourSA and Marketzade 21–22 %. A101, Migros, Macrocenter, Hapeloğlu, Kale, Onur and
Söz have under 1 %.

**How accurate is each method?** (product-weighted over the 12 stores)

| Metric | A0 carry back | A1 trend + FX | **A2 food CPI** | A3 trend + CPI | B Wayback | Bg Wayback, gap density |
|---|---|---|---|---|---|---|
| Error in 48-day store inflation (abs., % points) | 4.06 | 2.62 | **1.58** | 3.36 | 1.49 | 1.56 |
| Price error (MAPE, %) | 4.19 | 4.99 | 5.46 | 5.14 | 5.27 | 5.29 |
| Price-change days found (F1) | 0.00 | 0.03 | 0.08 | 0.06 | 0.08 | 0.08 |

Actual inflation over the 48-day windows was 2.3 % to 7.4 % per store. Food CPI rose 3.8 % to 4.7 % over the same
windows.

## Reading

1. **Food CPI is what makes the regression work.** Moving prices with the official food CPI (A2) cuts the
   inflation error from 2.62 to 1.58 points. A time trend and the dollar rate (A1) assume a steady pace and miss
   the early-year jump; food CPI rose 6.6 % in January and 6.9 % in February.
2. **Fitting the CPI coefficient per store (A3) is worse than not fitting it.** The known period (Apr – Oct) has too
   little month-to-month variation in food CPI to pin down a store-specific coefficient. Some came out negative.
   A fixed pass-through of 1 is more robust.
3. **Wayback adds little on top of A2.** Even assuming perfect parsing, it improves the inflation error by 0.02–0.09
   points out of about 1.6. A covered product typically has one capture in the whole gap. One price pins that
   product's level on one day, but not its path.
4. **No method recovers price-change days.** All have F1 ≤ 0.08. If the analysis needs the exact days prices changed
   (docs/analysis.md), the gap cannot be filled for that purpose. Those days should be left out rather than imputed.
5. **Carry-back has the lowest per-product error, but the worst index.** In 48 days most individual prices don't
   change, so repeating the later price is often exactly right. But it shows zero inflation. For an index, the
   inflation error is the relevant measure.
6. **Stores don't all follow food CPI.** Gürmar (7.4 %) and Migros (5.6 %) rose faster than food CPI over their
   windows; A101, Hapeloğlu and Kale (2.3–2.5 %) rose slower. A2 is off by up to 3.8 points for single stores, and
   the errors partly cancel in the pooled figure.

**Recommendation:** fill the gap with **regression on TÜİK food CPI** (A2). It is simple, needs no store-specific
fitting, and has the lowest error among methods that don't need Wayback. Collecting from Wayback is not worth it
for imputation: at 12 % product coverage with about one capture each, it improves the index by less than 0.1
points. Use it, if at all, as a spot check of A2's price levels for the few stores with high coverage
(BizimMarket, HappyCenter, Şok).

## Caveats

- B assumes perfect parsing of every captured page. Real parsing would do somewhat worse.
- The stores with the highest Wayback coverage (BizimMarket, HappyCenter, Şok, Cagri, Mopas, Sarıyer, Ideal)
  scraped too few days to be backtested. Bg estimates their effect by applying their density to the tested stores.
- Archived category / listing pages can show many prices on one page. They are not counted here because which
  products they show is unknown until they are downloaded.
- Monthly CPI changes are spread evenly over each month. TÜİK's index compares monthly averages, so this is an
  approximation within the month.
- Only the food CPI group is used. Several stores also sell non-food items (cleaning, personal care); using the
  matching CPI group for those products may improve A2 further.
