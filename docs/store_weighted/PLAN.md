# Test run: store-weighted prototype on the ASYU windows (loader unchanged)

## Context
Before changing the loader or building the full module, the user wants to see how the new
two-stage store-weighted method performs on the same windows as the ASYU paper
(`asyu2026/cpi_weighted_inflation.pdf`, Table III/VI):

| Window | Dates | Paper (tuik_weighted_products) |
|---|---|---|
| March | 2026-03-01 → 2026-04-01 | 2.00 |
| April | 2026-04-01 → 2026-05-01 | 1.16 |
| May   | 2026-05-01 → 2026-06-01 | 0.62 |

The paper's values are already in `Inflations/Datas/Final_Reports/turkey_inflation_summary.csv`
(1.9959 / 1.1557 / 0.6188). Nothing needs re-running for the baseline.

Constraint: **no repo changes**. `turkey_inflation.py`, the loader and `Final_Reports/` stay untouched.
Everything goes into the scratchpad:
`/private/tmp/claude-501/-Users-onurkaandemirtas-Desktop-Projects-InflationResearchStudy/2b545a0f-6685-4c41-93a9-d823afca52a3/scratchpad/store_weighted/`

Store coverage with the current loader (verified by a read-only test load):
- 03-01: 23 stores (01: 13, 04: 9, 06: 1)
- 04-01: 56 stores (01: 11, 03: 9, 04: 24, 05: 11, 06: 1)
- 05-01: 64 stores (01: 10, 03: 9, 04: 19, 05: 14, 06: 2, 08: 2, 13: 8)
- 06-01: 18 stores (01: 3 = Gürmar, Hapeloğlu, Marketzade)

So the May window is thin. A June window (06-01 → 07-01) is not computed: scraping nearly
stopped between 06-03 and 08-10, leaving about 5 stores and Gürmar alone for food. This is reported as a note.

## Approach: one standalone script `prototype_store_weighted.py` (scratchpad)
Reuse rather than rewrite. Import from `Inflations/Codes/turkey_inflation.py`:
`_load_all_stores` (current loader, unchanged), `_norm`, `_OUTLIER_THRESHOLD` (80%).
Use the same inner join on (store, canonical_key, tuik_category, sector) as `_compute_metrics`.

1. **Subclass classification (all categories).** Parse `Inflations/Codes/product-to-ctagory/tuik_cpi_categories_comma.csv` (decimal commas; 174 subclasses, 428 leaf items) into 5-digit subclass weights per division. Products are classified in two steps:
   - (a) Exact match in `product-category-map.csv` (`_norm`(collected_string) → 7-digit code → 5-digit prefix). On 2026-05-01 this covers only **12%** of products (food 28%, clothing 7%, homegoods 7%, cosmetics 11%, tech/health 0%), so it can't be used alone.
   - (b) Otherwise, match on TÜİK leaf names (e.g. "Ekmek", "Bisküvi", "Makarna"), Turkish-normalised. A product word must start with the leaf word, so plural or suffixed forms like "bisküviler" still match. Longest leaf name first.

   Both steps accept a code **only if its division equals the store's sector division**, so the clothing→coffee and collar→bicycle noise is dropped. Everything else counts as unclassified and is reported as `classified_share`.
2. **Stage 1 (per store).** `R_{m,c}` = Jevons (geometric mean) of matched price relatives in subclass c, with at least 3 SKUs. `π_m = Σ W_c R_{m,c} / Σ W_c − 1` over the store's subclasses, plus `basket_coverage_pct`.
3. **Stage 2 (per division, subclass level).** `Π_d = Σ_c W_c Σ_m w̃_{m|c} R_{m,c} / Σ_c W_c − 1`. Also report `pi_store_avg = Σ w_m π_m`. Fallback: if a division has under 40% classified SKUs, use a division-level Jevons over all matched SKUs of each store, weighted by store, and flag it.
4. **Stage 3 (aggregate).** TÜİK 2-digit weights, renormalised over the observed divisions, **excluding rent** as in the paper. Rent is shown separately as in the paper (equal-city).
5. **Store weights (`weights_test.csv` in scratchpad, all status=estimated, with a source column).**
   - **Food:** branch counts from `MARKET_WEIGHTING_AND_INFLATION_METHODOLOGY.md` §3, with segments from §4. Segment-preserving renormalisation, so absent BİM/Şok weight stays with the hard discounters present in the window.
   - **Clothing (03), Home/Construction (05), Cosmetics (13), Tech (08), Health (06):** quick web research of branch counts for the stores present on these dates, done by one research subagent. Each row gets a source URL. Any store without a found number gets the segment median, flagged `imputed`.
   - **Bases:** `branch` and `equal`. Revenue is included only where a sourced figure is found. Otherwise the `revenue` basis is omitted rather than invented.
6. **Outputs (scratchpad).** `leaderboard_{window}.csv` (store π, rank, coverage, classified_share, weights), `division_{window}.csv`, `comparison.csv`, and a short markdown summary. The summary has a table of windows × {paper Carli, prototype equal, prototype branch} per division and aggregate, plus n_stores and matched SKUs, next to TÜİK/ENAG/İTO from Table III.

## Reading the results
- **Paper vs prototype at equal weight:** the effect of the formula (Carli → subclass Jevons + subclass weights).
- **Prototype equal vs branch:** the pure effect of market weighting.
- Watch `classified_share`. If the map classifies little of a division, that division's number mostly reflects the fallback.

## Time estimate (measured: loading one date takes 1.4 s, the map 0.2 s)
- Write the script: about 10–15 min. Branch-count research runs in parallel in a subagent: about 5–10 min.
- **Inflation calculation itself: about 2–5 min** (4 dates to load plus regex classification of about 260k names per date).
- Check results and write the summary table: about 5 min.
- **Total: about 25–35 min**, almost all of it building the script. The calculation itself takes a few minutes.

## Verification
- Run `uv run python -m src.store_weighted.prototype_store_weighted` from the repo root. It only reads upstream data and writes to `reports/store_weighted/`.
- Sanity checks inside the script: per-division weights sum to 1; with equal weights and the division fallback, the result moves the same way as the paper's category values (Food 2.22 / 1.84 / 1.26); classified_share is printed per store.
- `git status` afterwards shows no new or changed files in the repo.
