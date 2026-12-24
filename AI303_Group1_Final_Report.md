# AI303 Group 1 Final Report

## Forecasting Inflation with Web-Scraped Prices

Özyeğin University, Inflation Research Study<br> Group members: Arhan, Doruk, Kadir, Kenan, Onur<br> 18 December 2026

This report combines our three earlier reports: the project report, the fresh vs shelf-stable food report and the December 2026 forecast. It adds an explanation of the methods (Section 3) and an evaluation of the forecasts by the direction of price changes, using classification metrics (Section 5.6).

## 1. Introduction

We tried to forecast inflation from the daily prices that the project scrapes from Turkish online retailers (InflationResearchStudy, 2026). We worked at three levels: single food products, a daily food index, and a daily basket index of all 13 CPI groups. We used classical time-series models (ARIMA, SARIMA, AutoARIMA, VAR/VARMA, GARCH) and, later, ETS, a Bayesian ridge regression and two neural networks (GRU, TCN).

**Main findings.** No model forecast daily prices better than simple benchmarks such as "no change" or "the past trend continues". The only improvement came from adding seasonality from official TÜİK data, so it came from outside our data, and it was not statistically significant. By direction, the next day's change can be predicted a little from the last day's change, but not one week or one month ahead. Fresh and shelf-stable food behave very differently. Finally, for the eight groups (80 % of the basket) with usable data for October and November 2026, our scraped inflation was within 0.1 points of TÜİK's figure for the same groups in both months. From these two months we forecast December 2026 headline inflation at **+1.22 %**.

## 2. Data

Scraping started in February 2026 and covers supermarkets, clothing chains, rent listings in more than 70 cities, energy and transport tariffs, and services. Each product is assigned to a COICOP 2018 subclass. Between 3 June and 11 August only one or two food stores were scraped on most days, and several non-food groups start only in August–October.

**Indices.** Monthly inflation was computed with TÜİK's method: the monthly mean price of each product, the geometric mean (Jevons) of the price relatives within each item, and TÜİK 2026 basket weights above the subclass level (ILO et al., 2020; TÜİK, 2026c). For forecasting we built daily indices. In each store, products are matched by name, a Jevons index is computed per subclass, and subclasses are weighted by TÜİK weights. Each day is compared with the store's first observation of the month, and stores are combined by their number of branches. The models use the daily log change r<sub>t</sub> = 100 · Δlog I<sub>t</sub>.

**Gaps.** For the summer gap, each store's prices before and after the gap were linked directly, and only the daily path in between was filled, using the official monthly CPI. This was the best of the methods we tested (1.58 points of error over a 48-day test gap, against 2.62 for a trend and the exchange rate). Filled days are never used as forecast targets.

## 3. Methods

**Benchmarks.** *Persistence* (random walk): tomorrow equals today. *Historical mean*: the average past daily change times the horizon. *Drift*: the same, using only the last 30 days. Simple benchmarks like these are known to be hard to beat for inflation (Atkeson and Ohanian, 2001; Stock and Watson, 2007).

**ARIMA, SARIMA, AutoARIMA.** ARIMA(p, d, q) explains today's change by a constant, the last p values (AR) and the last q forecast errors (MA), after differencing d times (Box et al., 2015). SARIMA adds a seasonal term; we used a weekly one (lag 7) because chains run weekly promotions. The orders are chosen by AIC or by BIC (Schwarz, 1978), which penalise extra parameters. BIC penalises more, so we used it for the short daily series. AutoARIMA searches the orders automatically (Hyndman and Khandakar, 2008). The Ljung–Box test (Ljung and Box, 1978) checks that no autocorrelation is left in the residuals.

**VAR and VARMA.** A VAR (Sims, 1980) explains each chain's daily change by the past changes of all chains, and VARMA adds MA terms. We used them to test whether one chain's price moves lead another's (Granger causality). If BIC chooses zero lags, no chain helps to predict another.

**GARCH.** GARCH(1,1) (Bollerslev, 1986) lets the error variance depend on yesterday's shock and variance, so that volatile periods can cluster. The ARCH-LM test (Engle, 1982) checks for such clustering first. GARCH changes the width of the forecast intervals, not the forecast itself.

**Official seasonality (Doruk).** Typical monthly inflation relative to the yearly trend was estimated from TÜİK's CPI for 2015–2025 with a robust regression, including religious holidays (Diyanet, 2026). It was then spread over the days of each month, with the November slowdown placed on the campaign days. These effects were added to six models:

- drift and SARIMA;
- ETS, exponential smoothing that weights recent values more (Hyndman and Athanasopoulos, 2021);
- a Bayesian ridge regression whose coefficients are pulled towards the official estimates (MacKay, 1992);
- two neural networks, GRU, a recurrent network (Cho et al., 2014), and TCN, a convolutional network over a window of past days (Bai et al., 2018).

**Price-change days (Kadir).** Promotions were filtered out of each price, and a change was defined as a move of more than 0.5 % in the regular price. Changes were counted by weekday and day of the month for each chain. Rules found on February–June were tested on August–October.

**Monthly forecast by simulation (Onur).** For each group, an ARIMA chosen by BIC was fitted to the daily changes of October–November (61 days for eight groups, 42–49 for the five without usable daily data before mid-October), and 2,000 December paths were simulated. On each path, monthly inflation was computed as TÜİK does (December average against November average), and the groups were combined with TÜİK weights. The percentiles of the simulated values give the 80 % and 95 % ranges.

**Evaluation.** All forecasts are out of sample. For the daily indices we used a rolling origin: train on the first 70 % of days, forecast 1, 7 and 30 days ahead, move forward, refit and repeat. Error size is measured by RMSE and MAE. The Diebold–Mariano test (Diebold and Mariano, 1995) checks whether two models' errors differ significantly. Interval coverage is the share of actual values inside the 95 % interval.

**Direction metrics.** Each forecast is treated as a classifier: a positive forecast change means "up". Comparing it with the actual direction gives the confusion matrix (TP, FP, FN, TN, with "up" as the positive class). From it we compute:

- **accuracy**, the share of correct directions;
- **precision**, **recall** and **F1** for "up" and for "down";
- **balanced accuracy**, the mean recall of the two classes, which is 0.50 for a rule that always says "up";
- **MCC**, the correlation between forecast and actual direction, where 0 means no skill (Matthews, 1975);
- the **Pesaran–Timmermann (PT) test**, which tests whether the directions are better than chance (Pesaran and Timmermann, 1992). It is given for 1-day forecasts only, because longer windows made on consecutive days overlap.

Food prices rise on about two days out of three, so always saying "up" is already about 66 % accurate. A model has direction skill only if it beats this majority baseline.

## 4. Work done by each member

- **Arhan:** forecast about 4,450 single food product prices one day ahead with ARIMA, SARIMA, AutoARIMA, VARIMA and GARCH. Also tested gap filling and compared our subclass inflation with TÜİK's (TÜİK, 2026a).
- **Onur:** built the daily food index and forecast it with ARIMA, VAR/VARMA and GARCH. Filled the summer gap in the daily indices, carried out the fresh vs shelf-stable analysis, made the December 2026 forecast and ran the direction evaluation.
- **Kenan:** forecast the daily basket index of all 13 groups with AutoARIMA and drift models, directly and bottom-up with TÜİK weights.
- **Doruk:** added official seasonality and holiday effects to six models and tested them on 1–26 November.
- **Kadir:** analysed on which days of the week and month the chains change their prices.

## 5. Results

### 5.1 Product prices

Over three test periods, repeating the last price beat every model (Table 1). GARCH and VARIMA also lost to persistence on the days they could be evaluated. Filling missing days before fitting made all models worse.

*Table 1. Mean absolute one-day error of the log price (%).*

| Persistence | AutoARIMA | ARIMA | SARIMA |
|---:|---:|---:|---:|
| **0.98** | 1.33 | 1.35 | 1.41 |

### 5.2 Daily food index

We ran the backtest twice, with data up to 5 November and up to 17 December (Table 2). In the first run, BIC chose a constant drift (0.042 % per day) with a small weekly pattern. It beat the random walk at 30 days but not the historical mean, and its 30-day intervals covered only 72 % of actual values. In the second run, which includes the November campaign season, no model beats the random walk at any horizon. The drift is no longer significant, and the trend models lose at 30 days because food prices fell in November. In both runs the VAR selected zero lags and the ARCH-LM test found no volatility clustering.

*Table 2. RMSE of the cumulative change of the food index (percentage points).*

| Model | 1 day | 7 days | 30 days |
|---|---:|---:|---:|
| **Data up to 5 November** | | | |
| SARIMA (BIC) | 0.274 | 0.576 | 1.350 |
| Historical mean | 0.273 | **0.487** | **1.315** |
| Random walk | 0.280 | 0.618 | 2.117 |
| **Data up to 17 December** | | | |
| ARIMA (BIC) | 0.536 | 1.113 | 2.387 |
| Historical mean | 0.531 | 1.031 | 2.408 |
| Random walk | **0.531** | **1.025** | **2.024** |

### 5.3 Basket index of all 13 groups

AutoARIMA and drift were slightly better than persistence, but only through the trend, and no difference was significant (Table 3). Forecast group by group, AutoARIMA lost to persistence in 11 of 13 groups.

*Table 3. Basket index, last 30 days (RMSE; Diebold–Mariano p-value against persistence).*

| Horizon | Persistence | AutoARIMA | Drift | Bottom-up (TÜİK weights) |
|---|---:|---:|---:|---:|
| 1 day | 3.70 | 3.63 (p = 0.62) | – | 3.56 (p = 0.17) |
| 7 days | 10.77 | 9.01 (p = 0.14) | 8.99 (p = 0.12) | – |

### 5.4 Adding official seasonality

Official seasonality lowered the error of five of six models (Table 4). The gain comes from the official data, and none of the improvements was significant over 26 test days. A model without seasonality forecast November inflation just as well (1.09 % against the actual 1.11 %).

*Table 4. Average RMSE at 1, 7 and 14 days, 1–26 November.*

| | Drift | SARIMA | Bayesian ridge | GRU | TCN | ETS |
|---|---:|---:|---:|---:|---:|---:|
| Without seasonality | 0.1986 | 0.1980 | 0.2015 | 0.2267 | 0.2329 | **0.2096** |
| With seasonality | **0.1806** | **0.1886** | **0.1849** | **0.2120** | **0.2111** | 0.2250 |

### 5.5 Fresh vs shelf-stable food

The 91,000 food products were labelled fresh (meat, fish, eggs, fruit, vegetables, bread, daily dairy) or shelf-stable, using their TÜİK subclass and corrections by product name. By TÜİK weight, fresh products are 22 % of the food basket.

*Table 5. Fresh and shelf-stable food prices.*

| | Fresh | Shelf-stable |
|---|---:|---:|
| Price increase, 22 Feb – 2 Jun | **+10.2 %** | +1.1 % |
| Price increase, 12 Aug – 13 Dec | **+5.8 %** | +1.8 % |
| Typical daily price movement | 1.2 % | 0.2 % |
| How long a price usually stays the same | about 18 days | about 50 days |
| Average size of a price change | 17 % | 21 % |

- **Speed and volatility.** Fresh prices rose much faster and move about 6 times as much from day to day.
- **Different months.** The two groups drove food inflation at different times: fresh in March (+8.2 %), shelf-stable in September and November. November's −2.3 % in food came entirely from shelf-stable "Efsane Kasım" / Black Friday discounts.
- **How prices change.** Shelf-stable prices change rarely and by large steps, mostly promotions starting or ending.
- **Weekly cycle.** Fresh prices fall on Thursdays (about −1 %) and rise again on Mondays, which explains the weekly pattern in total food.
- **Forecasting.** The weekly cycle lets ARIMA forecast the next day's fresh prices 15 % better than no change. At one week and one month, no model beats no change for either group.

![monthly](reports/freshness/figures/monthly_mom.png)

### 5.6 Direction of change (classification metrics)

We scored 1-, 7- and 30-day forecasts of the total, fresh and shelf-stable food indices by direction. The test origins run from 15 September to 12 December 2026, one per day, which gives 89 one-day forecasts per index. Besides the models we used two simple rules: the **majority direction** of past days (for total and shelf-stable food, always "up") and **momentum** (the same direction as the last h days).

*Table 6. Direction of the next day's change (89 forecasts). The index rose on 67 %, 62 % and 66 % of the days. "–": the forecast never said "down".*

| Index | Forecast | Accuracy | Balanced acc. | F1 up | F1 down | MCC | PT p |
|---|---|---:|---:|---:|---:|---:|---:|
| Total food | ARIMA | 0.54 | 0.53 | 0.62 | 0.42 | 0.06 | 0.28 |
| | Always up / historical mean | 0.67 | 0.50 | 0.81 | – | – | – |
| | Drift (30-day) | 0.62 | 0.57 | 0.72 | 0.41 | 0.13 | 0.11 |
| | Momentum | **0.71** | **0.67** | 0.78 | **0.55** | **0.34** | **0.001** |
| Fresh | ARIMA | 0.57 | 0.54 | 0.67 | 0.41 | 0.08 | 0.24 |
| | Historical mean (always up) | 0.62 | 0.50 | 0.76 | – | – | – |
| | Drift (30-day) | **0.64** | **0.60** | 0.73 | **0.47** | **0.21** | **0.025** |
| | Momentum | 0.58 | 0.56 | 0.67 | 0.45 | 0.12 | 0.14 |
| Shelf-stable | ARIMA | 0.73 | 0.63 | 0.82 | 0.45 | 0.35 | **<0.001** |
| | Always up / historical mean | 0.66 | 0.50 | 0.80 | – | – | – |
| | Drift (30-day) | 0.72 | 0.69 | 0.79 | 0.59 | 0.38 | **<0.001** |
| | Momentum | **0.75** | **0.72** | 0.81 | **0.63** | **0.45** | **<0.001** |

*Table 7. Confusion matrices, shelf-stable food, one day ahead.*

| | ARIMA: up | ARIMA: down | Momentum: up | Momentum: down |
|---|---:|---:|---:|---:|
| Actually up (59) | 55 | 4 | 48 | 11 |
| Actually down (30) | 20 | 10 | 11 | 19 |

- **One day ahead.** Always saying "up" already gives 62–67 % accuracy but never catches a fall. ARIMA is *worse* than this for total food. The best rule for total food is momentum (71 %, MCC 0.34, p = 0.001), and for shelf-stable food momentum, drift and ARIMA are all significant. The shelf-stable ARIMA catches a third of the falls, while momentum catches almost two thirds (Table 7). Fresh food is hardest: only the drift is better than chance.
- **Longer horizons.** At 7 days nothing beats always "up" for total food, and momentum is only slightly better for fresh (61 % against 58 %) and shelf-stable food (74 % against 70 %). At 30 days ARIMA and the historical mean always say "up", while the 30-day change was positive in only 47–57 % of the windows, and no rule does better.
- **13 groups, monthly.** In the November rehearsal of the December forecast (Section 5.7), ARIMA got right in 9 of 13 groups whether inflation would speed up or slow down from October (accuracy 0.69, MCC 0.32, PT p = 0.12). Always saying "slower" gets 10 of 13 but catches none of the 3 groups that sped up.

**What this shows.** There is short-lived momentum: promotion waves reach different chains on different days, so the index moves in the same direction for a few days. It is gone within a week, and the models' longer forecasts carry no direction information beyond "prices rise". All test days fall in one autumn, so this should be checked on a longer period. Every metric and forecast is in `reports/direction/` (code: `src/forecasting/direction.py`).

### 5.7 December 2026 forecast

From October–November data only, Onur forecast December 2026 with the simulation of Section 3. Eight groups (80 % of the basket) have usable data for both months and the months before them. For them, scraped inflation was close to TÜİK's figure for the same groups: 3.21 % against 3.29 % in October, 1.23 % against 1.32 % in November (TÜİK, all groups: 2.58 % and 1.11 %). Alcohol and tobacco, health, education, restaurants and hotels, and insurance had no usable daily data before mid-October, so they have no monthly average. October is the weaker of the two months, because fewer stores were scraped in September: transport and recreation have data on only 10 of its 30 days, and recreation comes from a single store. November is the first full month for all 13 groups. From 1 November to 1 December, prices rose by 1.03 % across all 13 (0.88 % with stores chosen month by month). TÜİK's 1.11 % compares monthly averages, so the two are not exactly the same measure, and large group differences cancel out: food reads too low (0.3 % against 2.2 %), and health (2.5 % against 0.1 %) and restaurants and hotels (2.7 % against 0.4 %) too high. Individual groups are noisier. Clothing reads too high and housing too low in November, and these two errors partly cancel. Before forecasting, broken scrapers were removed (Appendix B).

*Table 8. December 2026 forecast (December average against November average).*

| | Forecast | 80 % range | 95 % range |
|---|---:|---:|---:|
| **Headline CPI** | **+1.22 %** | 0.71 … 1.75 % | 0.40 … 2.02 % |
| Food | +1.22 % | −0.20 … 2.63 % | −0.88 … 3.42 % |

![groups](reports/forecast_dec/division_forecast.png)

In 8 of 13 groups BIC chose a constant trend plus noise. No group showed volatility clustering, so GARCH was not needed.

**Checks.**

- **Rehearsal.** The same procedure, run on October only, forecast November at 1.61 % (95 % range 0.83–2.39 %) against TÜİK's 1.11 %. It beat the simple trend (1.67 %) and "same as last month" (2.71 %), and most of the error came from clothing's seasonal jump.
- **Early December.** Over 1–11 December, the last day on which all groups were scraped, the headline fell by 0.27 % against an expected +0.33 %, inside the 95 % range. Checked on each group's own data (to 11–17 December), 11 of 13 groups were inside their range.
- **Final test.** TÜİK publishes December inflation on 5 January 2027.

*Limitations.* Two months cannot show December's seasonal pattern. Scraped food runs below TÜİK, and rent from listing prices rarely changes, so the food and housing forecasts are probably too low.

## 6. Why the data cannot support daily forecasting

- **Too short.** About ten months of data contain each yearly pattern (January price increases, clothing seasons, autumn education fees) at most once. Test periods of 26–90 days are too short for significance, and results change when a few weeks are added (Section 5.2).
- **Missing data.** Until the summer, more than 80 % of basket-weighted product-days had to be filled in most months, and the faulty Gürmar scraper (6 May – 17 August) made things worse. Filled months mostly repeat official inflation. November is the first full month for all 13 groups.
- **How prices move.** Prices stay flat for weeks and then jump, on days that differ by chain: A101 on Saturdays, Migros on Thursdays, Gürmar and Kim around the start of the month (Kadir; see also Cavallo, 2018). Models that only see past prices cannot time these jumps, so they lose to persistence. In an index the jumps average into a trend that the historical mean already captures.
- **Detailed groups do not follow TÜİK.** For 49 food subclasses the average difference from TÜİK was 4.2 points, as bad as assuming zero inflation, mostly because of fresh fruit and vegetables. At the headline level, errors cancel and the match is close.

## 7. Conclusions

Our scraped prices cannot yet forecast daily prices better than simple benchmarks, either by size of error or by direction beyond the next day. They are more useful for monthly inflation: for the eight groups with usable data they came close to TÜİK in October and November and gave a December forecast that so far is consistent with the data. Fresh and shelf-stable food should be modelled separately.

Daily forecasting would need at least two years of continuous scraping, stable product identifiers and monitored scrapers. A more realistic target is monthly inflation by group, as in the successful studies with online prices (Aparicio and Bertolotto, 2020; Macias et al., 2023), with the scraped index as one input next to official seasonality, price-change days, the exchange rate and fuel prices. TÜİK's December figure (5 January 2027) will test our +1.22 % forecast.

## Appendix A. Corrections made during the project

- **Outlier filter.** The shared code's filter kept −50 % promotion prices but dropped the +100 % return to normal, pulling chained indices down by up to 39 %. It was fixed on 6 November.
- **Monthly anchoring.** Comparing each day with the store's first price of the month removed most of the drift of promotion-heavy chains.
- **Clothing.** Comparing all listed prices per item type, instead of the same products over time, fixed a false −40 % in clothing.
- **October and November inflation (24 December).** Earlier versions gave 2.57 % and 1.12 %, then 2.73 % and 1.18 %. They counted groups or days without data as "no price change". The corrected values, for the eight groups with usable data, are 3.21 % and 1.23 %. Earlier versions also said that all 13 groups were complete in October. The December forecast is not affected.

## Appendix B. Data problems found in the December forecast

- **Tarım Kredi (food).** A new scraper from 4 November saved only 11–200 products instead of about 2,700, which showed a false −18 %. The store was removed.
- **Watsons (personal care).** Its file has been frozen since 14 October, and a change of product list showed a false +38 % jump. The store was removed.
- **Four clothing chains.** Too few products could be matched in October, so these chains were removed.
- **Rent.** It had been wrongly marked as missing and was added back (59 % of housing).

A store is removed only if its number of matched products collapses *and* its price moves by more than 10 % in the same month. Real moves with a stable product list, such as the LPG tariff increase and the start of the clothing season, are kept.

## References

Aparicio, D. and Bertolotto, M. I. (2020). Forecasting inflation with online prices. *International Journal of Forecasting*, 36(2), 232–247.

Atkeson, A. and Ohanian, L. E. (2001). Are Phillips curves useful for forecasting inflation? *Federal Reserve Bank of Minneapolis Quarterly Review*, 25(1), 2–11.

Bai, S., Kolter, J. Z. and Koltun, V. (2018). An empirical evaluation of generic convolutional and recurrent networks for sequence modeling. arXiv:1803.01271.

Bollerslev, T. (1986). Generalized autoregressive conditional heteroskedasticity. *Journal of Econometrics*, 31(3), 307–327.

Box, G. E. P., Jenkins, G. M., Reinsel, G. C. and Ljung, G. M. (2015). *Time Series Analysis: Forecasting and Control* (5th ed.). Wiley.

Cavallo, A. (2018). Scraped data and sticky prices. *Review of Economics and Statistics*, 100(1), 105–119.

Cho, K., van Merriënboer, B., Gulcehre, C., Bahdanau, D., Bougares, F., Schwenk, H. and Bengio, Y. (2014). Learning phrase representations using RNN encoder–decoder for statistical machine translation. *Proceedings of EMNLP 2014*, 1724–1734.

Diebold, F. X. and Mariano, R. S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics*, 13(3), 253–263.

Diyanet (2026). Dini günler takvimi [Religious days calendar]. Presidency of Religious Affairs of Türkiye. https://www.diyanet.gov.tr

Engle, R. F. (1982). Autoregressive conditional heteroscedasticity with estimates of the variance of United Kingdom inflation. *Econometrica*, 50(4), 987–1007.

Hyndman, R. J. and Athanasopoulos, G. (2021). *Forecasting: Principles and Practice* (3rd ed.). OTexts. https://otexts.com/fpp3

Hyndman, R. J. and Khandakar, Y. (2008). Automatic time series forecasting: the forecast package for R. *Journal of Statistical Software*, 27(3), 1–22.

ILO, IMF, OECD, UNECE, Eurostat and World Bank (2020). *Consumer Price Index Manual: Concepts and Methods*. International Monetary Fund.

InflationResearchStudy (2026). Daily scraped retail prices, COICOP 2018 groups 01–13. GitHub repository. https://github.com/urazkagangunes/InflationResearchStudy

Ljung, G. M. and Box, G. E. P. (1978). On a measure of lack of fit in time series models. *Biometrika*, 65(2), 297–303.

Macias, P., Stelmasiak, D. and Szafranek, K. (2023). Nowcasting food inflation with a massive amount of online prices. *International Journal of Forecasting*, 39(2), 809–826.

MacKay, D. J. C. (1992). Bayesian interpolation. *Neural Computation*, 4(3), 415–447.

Matthews, B. W. (1975). Comparison of the predicted and observed secondary structure of T4 phage lysozyme. *Biochimica et Biophysica Acta – Protein Structure*, 405(2), 442–451.

Pesaran, M. H. and Timmermann, A. (1992). A simple nonparametric test of predictive performance. *Journal of Business & Economic Statistics*, 10(4), 461–465.

Schwarz, G. (1978). Estimating the dimension of a model. *Annals of Statistics*, 6(2), 461–464.

Sims, C. A. (1980). Macroeconomics and reality. *Econometrica*, 48(1), 1–48.

Stock, J. H. and Watson, M. W. (2007). Why has U.S. inflation become harder to forecast? *Journal of Money, Credit and Banking*, 39(s1), 3–33.

TÜİK (2026a). Tüketici fiyat endeksi: COICOP 2018 alt sınıflarına göre aylık ve yıllık değişim oranları (2025=100) [Consumer price index by COICOP 2018 subclass, monthly and annual change]. Turkish Statistical Institute, data portal, retrieved 3 December 2026. https://data.tuik.gov.tr

TÜİK (2026c). 2026 CPI basket weights, as reported by BloombergHT, "TÜİK enflasyon sepetini güncelledi", https://www.bloomberght.com/tuik-enflasyon-sepetini-guncelledi-3768108, and Ekonomim, "Enflasyon sepetinde ağırlıklar değişti", https://www.ekonomim.com/ekonomi/enflasyon-sepetinde-agirliklar-degisti-gida-dustu-ulastirma-artti-haberi-873177
