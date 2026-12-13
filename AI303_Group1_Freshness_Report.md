# Fresh vs Shelf-Stable Food Prices

Özyeğin University, Inflation Research Study<br> Group members: Arhan, Doruk, Kadir, Kenan, Onur<br> 13 December 2026

## What we did

We split our scraped food prices into two groups and compared them:

- **Fresh:** meat, chicken, fish, eggs, fruit, vegetables, bread, yoghurt, ayran and daily milk.
- **Shelf-stable:** products that keep for months, such as pasta, rice, flour, biscuits, oil, sugar, canned and frozen food, cheese, UHT milk and drinks.

We labelled each of the 91,000 food products in the data separately. Each product started from its TÜİK category, and we then corrected it by its name. For example, *"çilekli süt"* (strawberry milk) is listed under strawberries in the store data but is not fresh, and *"dondurulmuş tavuk"* (frozen chicken) is not fresh meat. We then built a daily price index for each group from 26 supermarket chains, using the same method as our main food index. According to TÜİK weights, fresh products make up **22 %** of the food basket and shelf-stable products **78 %**.

## Main results

| | Fresh | Shelf-stable |
|---|---|---|
| Price increase, 22 Feb – 2 Jun | **+10.2 %** | +1.1 % |
| Price increase, 12 Aug – 13 Dec | **+5.8 %** | +1.8 % |
| Typical daily price movement | 1.2 % | 0.2 % |
| Products that change price on a given day | 5.3 % | 2.0 % |
| How long a price usually stays the same | about 18 days | about 50 days |
| Average size of a price change | 17 % | 21 % |

**1. Fresh prices rose much faster and moved much more.** Fresh food became about 10 % more expensive in spring alone, while shelf-stable food hardly changed. Fresh prices move about 6 times as much from day to day.

**2. The two groups drove food inflation at different times.** In March almost all food inflation came from fresh products (+8.2 % in one month). In September and November it came from shelf-stable products. November's fall in food prices (−2.3 %) came entirely from shelf-stable discounts during the "Efsane Kasım" / Black Friday season, while fresh prices went up by 1 %.

![monthly](reports/freshness/figures/monthly_mom.png)

**3. Fresh prices change often and by small steps. Shelf-stable prices change rarely and by big steps.** A fresh product's price usually changes every 2–3 weeks. A shelf-stable product keeps its price for about 7 weeks, and when it changes it is usually a promotion starting or ending, which moves the price by about 20 %.

![changes](reports/freshness/figures/price_changes.png)

**4. Fresh prices follow a weekly cycle.** Fresh prices drop on Thursdays (about −1 %) and go back up on Mondays (about +1.3 %). This matches weekly fruit-and-vegetable discounts, mainly at A101 but also at some other chains. Shelf-stable prices show no weekly pattern. This cycle explains the day-of-week effect we found earlier in the total food index.

![weekday](reports/freshness/figures/weekday.png)

**5. Forecasting.** Splitting the index helps only a little. The weekly cycle lets an ARIMA model predict the next day's fresh prices 15 % better than simply assuming no change. For 1-week and 1-month forecasts, no model beats the no-change forecast for either group, which is the same result as for total food. We also found no sign that changes in fresh prices lead changes in shelf-stable prices, or the other way round.

## Conclusion

Fresh and shelf-stable food prices behave very differently: fresh prices are volatile, seasonal and follow a weekly discount cycle, while shelf-stable prices are stable most of the time and move in occasional promotion waves. Treating food as one index mixes these two behaviours. A better approach would be to forecast the two groups separately, with a weekly pattern for fresh food and promotion-season effects for shelf-stable food, and then combine them with their 22 / 78 weights. We need a longer data history to test this properly.

## Limitations

- Our scraping has a gap from June to August. Those months, and fresh prices in late May, are left out.
- The product labels are based on rules, so a small number of products may be in the wrong group. A stricter definition of fresh (only raw meat, fish, eggs, fruit and vegetables) gives the same results.
- We have only one spring and one autumn of data, so we cannot yet tell regular seasonal patterns apart from one-off events.
