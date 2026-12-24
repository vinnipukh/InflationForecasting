# AI303 Group 1 Project Report

## Forecasting Inflation with the Scraped Price Data

Özyeğin University, Inflation Research Study<br> Group members: Arhan, Doruk, Kadir, Kenan, Onur<br> 11 December 2026

## 1. Introduction

The aim of our part of the project was to forecast inflation from the daily prices scraped from Turkish online retailers. We started with the classical time-series models: ARIMA and SARIMA (Box et al., 2015), AutoARIMA (Hyndman and Khandakar, 2008), VARIMA and GARCH (Bollerslev, 1986). Later we also tried drift and ETS models, a Bayesian ridge regression and two neural networks, GRU (Cho et al., 2014) and TCN (Bai et al., 2018). The prices come from the project's shared scraping repository (InflationResearchStudy, 2026). We worked at three levels: the prices of single food products, the daily food index, and a daily basket index covering all 13 groups.

After these experiments we concluded that the data, in their current form, cannot be used to forecast inflation. None of the models did better than the naive benchmarks, that is, assuming that tomorrow's value equals today's or that the average past trend continues. The models also did not find any structure in the data beyond that trend. The only experiment that improved the forecasts used seasonal patterns from official TÜİK data for 2015–2025 (TÜİK, 2026b), so the improvement came from outside our data, and even that result was not statistically significant.

In the rest of the report we first describe what each member did and what the results were (Sections 2 and 3). Section 4 explains why we think the data cannot support forecasting, and Section 5 lists what would have to change.

## 2. Work done by each member

Arhan forecast the prices of single food products one day ahead with ARIMA, SARIMA, AutoARIMA, VARIMA and GARCH, using a sample of about 4,450 products, and compared them with persistence. Arhan also tested how to fill the scraping gaps and compared our subclass inflation figures with the official TÜİK subclass figures (TÜİK, 2026a).

Onur built the daily food index and forecast it 1, 7 and 30 days ahead with ARIMA, VAR/VARMA and GARCH, comparing the results with the historical mean and a random walk. Onur also filled the June–July scraping gap in the daily indices.

Kenan forecast the daily basket index of all 13 groups 1 and 7 days ahead with AutoARIMA and drift models, both directly and by forecasting each group separately and adding them up with the TÜİK 2026 basket weights (TÜİK, 2026c).

Doruk added seasonal and holiday effects estimated from official TÜİK data for 2015–2025 and the religious holiday calendar of the Presidency of Religious Affairs (Diyanet, 2026) to six models and tested them on a locked period, 1–26 November 2026.

Kadir analysed on which days of the week and month the chains change their prices, which we wanted to use as an input for the models.

All forecasts were evaluated out of sample: the models were trained on earlier data and scored on later days that they had not seen.

## 3. Results

### 3.1 Product prices

Table 1 shows the one-day-ahead error for single food products over three test periods (May–June, September–October and 1–15 November). Simply repeating the last price was better than every model. The best model, AutoARIMA, had about 35% more error. GARCH and VARIMA, which could only be evaluated on fewer days, also lost to persistence on those days (1.38 against 1.05 and 1.34 against 1.15). Filling the missing days before fitting made all models worse (ARIMA went from 1.35 to 2.45), and removing products with many missing days did not change the results.

*Table 1. Mean absolute one-day error of the log price (%).*

| Model | Error |
|---|---:|
| Persistence | 0.98 |
| AutoARIMA | 1.33 |
| ARIMA | 1.35 |
| SARIMA | 1.41 |

### 3.2 Daily food index

The ARIMA model selected by BIC turned out to be a constant drift of 0.042% per day (about 1.3% per month) with a small weekly pattern. In the rolling backtest (Table 2) it beat the random walk, since prices keep rising, but it did not beat the plain historical mean. Its 30-day forecast intervals contained the true value only 72% of the time instead of 95%, because the drift almost doubled between spring and autumn. The VAR model with four large chains selected zero lags, which means that no chain's prices helped to predict another's, and in the GARCH models the volatility effect was estimated as zero.

*Table 2. RMSE of the cumulative change of the food index (percentage points).*

| Model | 1 day | 7 days | 30 days |
|---|---:|---:|---:|
| SARIMA (selected by BIC) | 0.274 | 0.576 | 1.350 |
| ARIMA(3,0,3) | 0.266 | 0.607 | 1.397 |
| Historical mean | 0.273 | 0.487 | 1.315 |
| Random walk | 0.280 | 0.618 | 2.117 |

### 3.3 Basket index of all 13 groups

For the basket index, AutoARIMA and the drift model were slightly better than persistence (Table 3), but the gain of AutoARIMA came only from the trend, which the drift model gives just as well. None of the differences was significant over the 30-day test period. When the groups were forecast one by one, AutoARIMA was worse than persistence in 11 of the 13 groups and failed on groups whose prices change only a few times a year, such as alcohol and tobacco, education and insurance.

*Table 3. Basket index, last 30 days (RMSE; p-value of the Diebold–Mariano test against persistence; Diebold and Mariano, 1995).*

| Horizon | Model | RMSE | p-value |
|---|---|---:|---:|
| 1 day | Persistence | 3.70 | – |
| 1 day | AutoARIMA | 3.63 | 0.62 |
| 1 day | Bottom-up with TÜİK weights | 3.56 | 0.17 |
| 7 days | Persistence | 10.77 | – |
| 7 days | Drift | 8.99 | 0.12 |
| 7 days | AutoARIMA | 9.01 | 0.14 |

### 3.4 Adding official seasonality

Our data contain no November, December or January, and no campaign days such as 11.11 or Black Friday, so the models cannot learn these periods from our data. In this experiment the seasonal effects were estimated from TÜİK data for 2015–2025 and added to the models. The error went down for five of the six models (Table 4). However, the information that helped comes from the official series and not from the scraped prices. Over 26 test days none of the improvements was statistically significant, and a model without the seasonal effects forecast official November inflation just as well (1.09% against the actual 1.11%).

*Table 4. Average RMSE at 1, 7 and 14 days ahead, test period 1–26 November.*

| Model | Without seasonality | With seasonality |
|---|---:|---:|
| Drift | 0.1986 | 0.1806 |
| SARIMA | 0.1980 | 0.1886 |
| Bayesian ridge | 0.2015 | 0.1849 |
| GRU | 0.2267 | 0.2120 |
| TCN | 0.2329 | 0.2111 |
| ETS | 0.2096 | 0.2250 |

## 4. Why the data cannot support forecasting

The first problem is the length of the data. Scraping started in February 2026, so we have about nine months, and less for several groups. Many inflation patterns repeat once a year, for example the January increase caused by the minimum wage and administered prices, the summer clothing sales and the education increases in autumn. Our data contain each of these at most once and many of them not at all. For the same reason the test periods could only be 26–30 days long, which is too short for any difference between models to become statistically significant.

The second problem is missing data. Weighted by the CPI basket, more than 80% of the product-days had to be filled in in most months, and 95–97% in January and February. Between 3 June and 11 August only one or two food stores were scraped each day, mostly Gürmar, and the Gürmar scraper itself was faulty from 6 May to 17 August (it saved the same 275 products about 19 times a day). We tested several ways of filling the gaps, and the best one was to move prices with the official monthly CPI (an error of 1.58 percentage points over a 48-day test gap, compared with 2.62 for a trend and the exchange rate; archived web pages in the Wayback Machine (Internet Archive, 2026) covered only 0.2% of product-days). This means, however, that the filled months mostly repeat official inflation and do not contain information of our own. Models that need a complete series, such as GARCH and VAR, could only use the 86 days after the summer gap.

The third problem is the way supermarket prices change. Prices stay the same for weeks and then jump, and Kadir's analysis of 16 chains showed that the days of these jumps depend on the chain: A101 mostly changes prices on Saturdays, Migros on Thursdays, and Gürmar and Kim on the first day of the month, although not regularly (Gürmar's first day held 5% of the month's changes in April but 49% in September). Cavallo (2018) finds the same step pattern in scraped prices from five countries. A model that only sees past prices cannot know when the next jump will happen or how large it will be. ARIMA-type models therefore predict small movements on the many days when nothing changes and miss the actual jumps, which is why they lose to persistence. This is in line with the forecasting literature, where simple benchmarks have long been hard to beat (Atkeson and Ohanian, 2001; Stock and Watson, 2007). When many products are combined into an index, the jumps average out into a fairly steady trend, and the historical mean already captures that trend.

Finally, the data do not follow official inflation closely at a detailed level. When we computed monthly inflation for the 49 food subclasses with the TÜİK method, the average difference from the official figures (TÜİK, 2026a) was 4.2 percentage points, which is the same as assuming zero inflation. Most of this difference comes from fresh fruit and vegetables (around 8 points), because packaged produce in online supermarkets does not follow the market prices that TÜİK collects. So even a perfect forecast of our own index would not be a good forecast of official inflation at this level.

## 5. What would be needed

We think forecasting would become possible with at least two years of continuous scraping without long gaps, so that the yearly patterns appear at least twice and longer test periods can be used. Products should have stable identifiers instead of being matched by name, and scrapers should be monitored so that errors like the Gürmar one are noticed within days. It would also be more realistic to forecast monthly inflation by group instead of daily prices, as the studies that succeed with online prices do (Aparicio and Bertolotto, 2020; Macias et al., 2023), using the scraped index as one input together with outside information such as official seasonality, the chains' price-change days, the exchange rate, fuel prices and minimum wage dates. Fresh fruit and vegetables would need a separate source, for example wholesale market prices.

The January 2027 figure will be a first check of the seasonal approach: the models with official seasonality forecast 2.9–3.1% for January, while the models without it forecast about 1.9%.

## Appendix: Corrections made during the project

While building the indices we found that the outlier filter in the shared code kept a −50% promotion price but removed the +100% return to the normal price, which pulled every chained index down, by up to 39% for some chains. This was fixed in `turkey_inflation.py` on 6 November. Comparing each day with the store's first price of the month, instead of the previous day, also removed most of the downward drift of chains with many promotions. In clothing, comparing the same products over time made the index fall by 40% while TÜİK rose by 28%, because old items are discounted and new-season items never match; comparing all listed prices for each item type fixed most of this.

The detailed tables for all numbers in this report are in our technical report, `REPORT_ALL_WORK.md`.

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

Hyndman, R. J. and Khandakar, Y. (2008). Automatic time series forecasting: the forecast package for R. *Journal of Statistical Software*, 27(3), 1–22.

InflationResearchStudy (2026). Daily scraped retail prices, COICOP 2018 groups 01–13. GitHub repository. https://github.com/urazkagangunes/InflationResearchStudy

Internet Archive (2026). Wayback Machine. https://web.archive.org

Macias, P., Stelmasiak, D. and Szafranek, K. (2023). Nowcasting food inflation with a massive amount of online prices. *International Journal of Forecasting*, 39(2), 809–826.

Stock, J. H. and Watson, M. W. (2007). Why has U.S. inflation become harder to forecast? *Journal of Money, Credit and Banking*, 39(s1), 3–33.

TÜİK (2026a). Tüketici fiyat endeksi: COICOP 2018 alt sınıflarına göre aylık ve yıllık değişim oranları (2025=100) [Consumer price index by COICOP 2018 subclass, monthly and annual change]. Turkish Statistical Institute, data portal, retrieved 3 December 2026. https://data.tuik.gov.tr

TÜİK (2026b). Tüketici fiyat endeksi bültenleri [Consumer price index bulletins], February–November 2026, and CPI series by COICOP group, 2015–2025. Turkish Statistical Institute. https://www.tuik.gov.tr

TÜİK (2026c). 2026 CPI basket weights, as reported by BloombergHT, "TÜİK enflasyon sepetini güncelledi", https://www.bloomberght.com/tuik-enflasyon-sepetini-guncelledi-3768108, and Ekonomim, "Enflasyon sepetinde ağırlıklar değişti", https://www.ekonomim.com/ekonomi/enflasyon-sepetinde-agirliklar-degisti-gida-dustu-ulastirma-artti-haberi-873177
