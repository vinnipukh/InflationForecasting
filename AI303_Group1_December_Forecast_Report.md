# Forecasting December 2026 Inflation from October–November Data

Özyeğin University, Inflation Research Study<br> Group members: Arhan, Doruk, Kadir, Kenan, Onur<br> 17 December 2026

## What we did

October and November 2026 are the first two months in which our scrapers collected prices **every day for all 13 CPI groups**, with no gaps to fill. We used only these two months to forecast December 2026 inflation.

- **Data.** Daily price indices for the 13 COICOP groups, built from the stores tracked by our daily scraping audit. The sources include supermarkets, clothing chains, rent listings in 73 cities, energy and transport tariffs, and service prices.
- **Model.** For each group we fitted an ARIMA model to the 61 daily price changes of October and November and chose the model by BIC. We tested the residuals for leftover autocorrelation (Ljung–Box) and for volatility clustering (ARCH-LM). For food we also fitted a VAR / VARMA model across the largest supermarket chains.
- **Headline.** We simulated 2,000 possible paths for December for each group and combined the groups with **TÜİK's 2026 basket weights**.
- **Definition.** We define monthly inflation the way TÜİK does: the **average price level of December against the average of November**.

## Are October and November reliable?

We compared our scraped inflation with TÜİK's official figures for the same months:

| | Our scraped data | TÜİK |
|---|---|---|
| October 2026, headline CPI | **2.57 %** | **2.58 %** |
| November 2026, headline CPI | **1.12 %** | **1.11 %** |

At the headline level, our data matches TÜİK within 0.01 percentage points in both months. Individual groups are noisier. Clothing reads too high in November (+6.0 % vs 0.83 %) and rent too low (housing −0.3 % vs 1.39 %), and part of the November match comes from these two errors cancelling out.

## The forecast

| | December 2026 forecast | 80 % range | 95 % range |
|---|---|---|---|
| **Headline CPI** | **+1.22 %** | 0.71 … 1.75 % | 0.40 … 2.02 % |
| Food and non-alcoholic beverages | +1.22 % | −0.20 … 2.63 % | −0.88 … 3.42 % |

![groups](reports/forecast_dec/division_forecast.png)

In 8 of the 13 groups, the best model by BIC is simply **a constant trend plus random noise**. The other groups:

- **Food:** also has a weekly pattern, from weekly discount cycles.
- **Housing, transport and restaurants:** have one short-memory term each.
- **Insurance:** prices change in rare steps, so we used a simple resampling model for it.

The tests found no volatility clustering in any group, so a GARCH model was not needed. The VAR for food found no lead–lag effects between chains.

## Does the model work?

**1. Rehearsal on November.** We repeated the whole procedure using **October only** and forecast November. We then compared the forecast with TÜİK's November figure, which the model had never seen:

| Forecast for November | Headline |
|---|---|
| Our model | 1.60 % (95 % range 0.82 … 2.38 %) |
| Simple trend (October's average daily change) | 1.67 % |
| "Same as last month" | 2.62 % |
| **TÜİK, actual** | **1.11 %** |

The actual value is inside the model's 95 % range, and the model beats both simple benchmarks. Most of the remaining error comes from clothing. October's new-season price increase was extended into November, and one month of data cannot tell that it is seasonal.

**2. December so far.** We scraped the first days of December but did not use them in the model. Over 1–11 December, prices across all groups fell by 0.27 %, while the model expected +0.33 %. The actual value is inside the 95 % range. 11 of the 13 groups are inside their own range. The two misses are communication (−6 % in early December) and alcohol & tobacco.

![path](reports/forecast_dec/headline_path.png)

**3. The final test.** TÜİK publishes December 2026 inflation on **5 January 2027**, and we will compare our forecast with it then.

## Data problems we found and corrected

Checking the data store by store showed several scraping errors. They would have distorted the forecast:

- **Tarım Kredi Kooperatif (food).** On 4 November the scraper was replaced. The new files contain only 11–200 products instead of about 2,700, so the store seemed to cut prices by 18 % in November. We removed it.
- **Watsons (personal care).** Since 14 October the same file has been saved again every day. The prices are frozen, and an earlier change of product list showed a false +38 % jump. We removed it.
- **Four clothing chains.** In October their files matched only a few hundred products, so their November changes were not reliable. We removed them.
- **Rent.** Our daily audit marked the rent source as missing, although rent is collected every day in 73 city folders. We added it back. Rent is 59 % of the housing group.

The rule we used removes a store only if the number of products we can follow collapses **and** its price moves by more than 10 % in the same month. Real price changes with a stable product list are kept, for example the LPG tariff increase and the start of the clothing season.

## Limitations

- **Short data.** Two months are too short to learn seasonal effects such as the end-of-year price lists, so December's seasonal pattern is not in the model.
- **Scraped food runs below TÜİK.** Our food index is lower than TÜİK's (October 2.2 % vs 3.5 %), because we follow the same products over time and miss price increases that come with new products. The food forecast is therefore probably too low.
- **Rent from advert prices.** Our rent comes from listing prices, which rarely change while a flat is advertised. TÜİK measures the rent tenants actually pay. Our housing forecast (+0.37 %) is therefore probably too low.
- **Some services are covered thinly.** Our scrapers cover less than half of the store weight in insurance and restaurants.
