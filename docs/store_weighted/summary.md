# Store-weighted prototype vs ASYU paper (loader unchanged)

Runtime: 12 s for all three windows.

## Aggregate (rent excluded, same as the paper)
| Window | TÜİK | ENAG | İTO | Paper (Carli) | Prototype, equal | Prototype, branch |
|---|---|---|---|---|---|---|
| March (03-01→04-01) | 1.94 | 4.10 | 2.97 | 2.00 | 1.20 | 1.13 |
| April (04-01→05-01) | 4.18 | 5.07 | 3.74 | 1.16 | 0.22 | −0.16 |
| May (05-01→06-01)   | 1.71 | 2.16 | 1.53 | 0.62 | −0.41 | −0.79 |

## By division
| | Paper | Equal | Branch | Stores |
|---|---|---|---|---|
| Food, Mar | 2.22 | 1.33 | 1.26 | 9 |
| Food, Apr | 1.84 | 1.05 | 0.53 | 10 |
| Food, May | 1.26 | −0.18 | −0.74 | 3 |
| Clothing, Apr | −1.34 | −3.43 | −3.87 | 8 |
| Clothing, May | −0.42 | −0.72 | −0.79 | 3 |
| Home/Constr., Apr | 1.95 | 1.36 | 1.35 | 10 |
| Home/Constr., May | 0.42 | 0.40 | 0.42 | 4 |
| Cosmetics, May | −0.69 | −2.54 | −3.16 | 2 |

## Where the gap comes from (food)
| Window | Carli per product (paper) | Jevons per product | Carli per store | Jevons per store |
|---|---|---|---|---|
| March | 2.22 | 1.28 | 2.02 | 1.33 |
| April | 1.84 | 0.89 | 1.79 | 1.05 |

Switching from arithmetic (Carli) to geometric (Jevons) averaging accounts for about 0.9 pp. Moving from product-level to store-level aggregation changes little.

## Caveats
- Every division fell below the 40%-classified threshold (food 34–37%, clothing 0–13%, home 6–15%). So every headline number uses the division-level Jevons fallback, not subclass weights.
- Branch weights: A101 is absent in March, so Migros gets 59%. In April A101 gets 87%, because it inherits the BİM/Şok/Tarım Kredi/Hakmar share.
- The May window has 3 food stores, with Gürmar at 257 SKUs carrying 60% weight. 2 cosmetics stores, with Dermomarket at 84% of SKUs.
- 21 of 39 non-food branch counts are missing and imputed. Online-only stores (0 branches) got segment-median weight in this run.

## v2: clothing aggregated at TÜİK 4-digit groups (gender optional, extra garment words, light stemming)
v1 results are kept in `v1/`.

| | v1 classified | v2 classified | v1 equal | v2 equal | v1 branch | v2 branch |
|---|---|---|---|---|---|---|
| Clothing, Apr | 8% | 93% (subclass method) | −3.43 | −3.47 | −3.87 | −4.16 |
| Clothing, May | 0.1% | 77% (subclass method) | −0.72 | −0.58 | −0.79 | −0.20 |
| Aggregate, Apr | | | 0.22 | 0.21 | −0.16 | −0.21 |
| Aggregate, May | | | −0.41 | −0.39 | −0.79 | −0.68 |

Spot check: 23 of 24 clothing matches are correct; the one error is a skirt with a "metal kemer" (belt) detail, filed as an accessory. The unclassified 8% is jewellery, wallets, key rings and shower gel, which correctly aren't clothing.
Clothing in April is still far below the paper (−1.34) because of weighting, not classification. In the paper Koton is 50% of SKUs (+0.3%). With store-level weights, Civil, Colins, LCW and Vakko (−6 to −8%) each count as much as Koton.
