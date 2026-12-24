# Forecasting December 2026 Inflation from October–November Data

Özyeğin University, Inflation Research Study<br> Prepared by: Onur<br> 17 December 2026

## What I did

I used only October and November 2026 to forecast December 2026 inflation, because these months have the best coverage. Eight of the 13 CPI groups (80 % of the basket) were scraped throughout both months, on 25–31 of October's 31 days. The other five (alcohol & tobacco, health, education, restaurants & hotels, insurance) had no usable daily data before mid-October. **November is the first full month for all 13 groups**, each scraped on at least 29 of its 30 days. Short gaps are filled by interpolation.

- **Data.** Daily price indices for the 13 COICOP groups, built from the stores tracked by our daily scraping audit. The sources include supermarkets, clothing chains, rent listings (38 cities with enough data), energy and transport tariffs, and service prices.
- **Model.** For each group I fitted an ARIMA model to the daily price changes of October and November (61 days for eight groups, 42–49 for the five that started later) and chose the model by BIC. I tested the residuals for leftover autocorrelation (Ljung–Box) and for volatility clustering (ARCH-LM). For food I also fitted a VAR / VARMA model across the largest supermarket chains.
- **Headline.** I simulated 2,000 possible paths for December for each group and combined the groups with **TÜİK's 2026 basket weights**.
- **Definition.** I define monthly inflation the way TÜİK does: the **average price level of December against the average of November**.

## Are October and November reliable?

I compared our scraped inflation with TÜİK's official figures for the same months:

| | Our scraped data (8 groups) | TÜİK, same 8 groups | TÜİK, all groups |
|---|---|---|---|
| October 2026 | **3.21 %** | **3.29 %** | 2.58 % |
| November 2026 | **1.23 %** | **1.32 %** | 1.11 % |

A monthly average needs prices for that month and the month before, so it exists for only eight groups. For these groups together, our data is within 0.1 percentage points of TÜİK in both months. TÜİK's all-groups figures are lower mainly because the five missing groups changed little (0.2–0.6 % in October). Individual groups are noisier. Clothing reads too high in November (+6.0 % vs 0.83 %) and rent too low (housing −0.3 % vs 1.39 %), and part of the November match comes from these two errors cancelling out.

**November for all 13 groups.** From 1 November to 1 December, prices rose by **1.03 %** across all 13 groups. TÜİK's November figure is 1.11 %, but it compares monthly averages, so the two are not exactly the same measure. The closeness also hides large differences that cancel out: food reads too low (0.3 % vs 2.2 %), and health (2.5 % vs 0.1 %) and restaurants & hotels (2.7 % vs 0.4 %) too high. With stores chosen month by month, the result is 0.88 %.

**October is the weaker month.** It is compared with September, when fewer stores were scraped. Transport and recreation have data on only 10 of September's 30 days, and recreation comes from a single store.

*Corrections, 24 December 2026: earlier versions gave 2.57 % and 1.12 %, then 2.73 % and 1.18 %. They counted groups or days without data as "no price change". They also said that all 13 groups were scraped every day in October. The December forecast is not affected.*

## The forecast

| | December 2026 forecast | 80 % range | 95 % range |
|---|---|---|---|
| **Headline CPI** | **+1.22 %** | 0.71 … 1.75 % | 0.40 … 2.02 % |
| Food and non-alcoholic beverages | +1.22 % | −0.20 … 2.63 % | −0.88 … 3.42 % |

![groups](reports/forecast_dec/division_forecast.png)

In 8 of the 13 groups, the best model by BIC is simply **a constant trend plus random noise**. The other groups:

- **Food:** also has a weekly pattern, from weekly discount cycles.
- **Housing, transport and restaurants:** have one short-memory term each.
- **Insurance:** prices change in rare steps, so I used a simple resampling model for it.

The tests found no volatility clustering in any group, so a GARCH model was not needed. The VAR for food found no lead–lag effects between chains.

## Does the model work?

**1. Rehearsal on November.** I repeated the whole procedure using **October only** and forecast November. I then compared the forecast with TÜİK's November figure, which the model had never seen:

| Forecast for November | Headline |
|---|---|
| My model | 1.61 % (95 % range 0.83 … 2.39 %) |
| Simple trend (October's average daily change) | 1.67 % |
| "Same as last month" | 2.71 % |
| **TÜİK, actual** | **1.11 %** |

The actual value is inside the model's 95 % range, and the model beats both simple benchmarks. Most of the remaining error comes from clothing. October's new-season price increase was extended into November, and one month of data cannot tell that it is seasonal.

**2. December so far.** Our scrapers collected the first days of December, but I did not use them in the model. Over 1–11 December, prices across all groups fell by 0.27 %, while the model expected +0.33 %. The actual value is inside the 95 % range. 11 of the 13 groups are inside their own range. The two misses are communication (−6 % in early December) and alcohol & tobacco.

![path](reports/forecast_dec/headline_path.png)

**3. The final test.** TÜİK publishes December 2026 inflation on **5 January 2027**, and I will compare my forecast with it then.

## Data problems I found and corrected

Checking the data store by store showed several scraping errors. They would have distorted the forecast:

- **Tarım Kredi Kooperatif (food).** On 4 November the scraper was replaced. The new files contain only 11–200 products instead of about 2,700, so the store seemed to cut prices by 18 % in November. I removed it.
- **Watsons (personal care).** Since 14 October the same file has been saved again every day. The prices are frozen, and an earlier change of product list showed a false +38 % jump. I removed it.
- **Four clothing chains.** In October their files matched only a few hundred products, so their November changes were not reliable. I removed them.
- **Rent.** Our daily audit marked the rent source as missing, although rent is collected in more than 70 city folders. I added it back, using the 38 cities with enough data. Rent is 59 % of the housing group.

The rule I used removes a store only if the number of products that can be followed collapses **and** its price moves by more than 10 % in the same month. Real price changes with a stable product list are kept, for example the LPG tariff increase and the start of the clothing season.

## Limitations

- **Short data.** Two months (six to seven weeks for five groups) are too short to learn seasonal effects such as the end-of-year price lists, so December's seasonal pattern is not in the model.
- **Scraped food runs below TÜİK.** My food index is lower than TÜİK's (October 2.2 % vs 3.5 %), because it follows the same products over time and misses price increases that come with new products. The food forecast is therefore probably too low.
- **Rent from advert prices.** The rent data comes from listing prices, which rarely change while a flat is advertised. TÜİK measures the rent tenants actually pay. My housing forecast (+0.37 %) is therefore probably too low.
- **Some services are covered thinly.** Our scrapers cover less than half of the store weight in insurance and restaurants.
