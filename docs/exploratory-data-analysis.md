# SmartSupply AI · Exploratory data analysis

[Notebook](../notebooks/03_exploratory_data_analysis.ipynb) · [Temporal protocol](temporal-protocol.md) · [Calendar tables](eda/tables.md) · [Training results](eda/training.json) · [Integrity checks](eda/integrity.json)

## Executive summary

A single order accounts for 74,215 of the training period's 3,620,617 gross units. A matching cancellation appeared 16 minutes later. Counting that order puts product 23166 at the top of the volume ranking. Removing that one line in a sensitivity calculation reduces its total from 76,720 to 2,505. A buyer should see both the order exposure and this reversal risk before committing stock.

Our proposed first target is **gross units booked per product over the next seven calendar days**, subject to reliable reporting coverage. We cannot observe unmet demand, inventory availability or fulfillment. No models were fitted.

## Dataset and methodology

Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [daily-v2 contract](data-contract.md) filters, deduplicates and aggregates invoice lines. The command verifies the pinned archive, quarantine and sales hashes. Only the corrected daily-v2 series supplies the product-day observations. Replaying the same workbook with v2 quarantine decisions adds missing line-level context for prices, order sizes and cancellations.

The [predeclared split](temporal-protocol.md) leaves 289 calendar days for exploration, from 1 December 2010 through 15 September 2011. There are 232 dates with accepted sales. Of 343,799 training lines, 332,334 contribute to 188,406 observed product days for 3,687 products. Every daily unit total agrees with the accepted lines, as do product coverage and the number of ambiguous prices. All figures below use this slice. The end-of-file check and gap reconciliation are separate integrity diagnostics.

## Statistical analysis

Each row below weights its own observations equally. Standard deviation is the sample estimate. Quartiles use inclusive linear interpolation. Missing dates do not enter the denominators.

| Unit of observation | Count | Mean units | SD | Min | Q1 | Median | Q3 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Product day | 188,406 | 19.22 | 181.60 | 1 | 2 | 6 | 16 | 74,215 |
| Active catalog date | 232 | 15,606.11 | 8,346.95 | 2,036 | 10,897.75 | 14,652 | 18,485.25 | 82,921 |
| Product over training | 3,687 | 982.00 | 2,567.73 | 1 | 42 | 250 | 908.5 | 76,720 |

![Counts by gross unit interval](eda/quantity.svg)

## Temporal patterns

Thursday has the highest observed median at 18,476 units. Sunday has the lowest at 5,407. Tuesday's mean of 19,272 exceeds its median of 15,663.5, reflecting the influence of large orders. There are no Saturday records. This could reflect business hours, order processing or capture practices. The data alone cannot distinguish them.

![Sales by observed date](eda/daily.svg)
![Median by weekday](eda/weekday.svg)

The first four observed weeks fully inside training averaged 86,678 units and the last four averaged 97,176.75, a 12.1% difference. The week of 27 December has no records and contributes to neither average. The January spike and uneven reporting make a persistent trend uncertain. July and August both have 26 observed dates, with 405,043 and 423,872 units respectively. September covers only 15 calendar days. There is too little history to infer recurring annual seasonality. See [all weekly and monthly totals](eda/tables.md).

![Monday to Sunday bookings](eda/weekly.svg)
![Monthly bookings](eda/monthly.svg)

## Product segmentation

The highest-volume tenth of products (369 SKUs) contributes 60.79% of gross units. Sort descending by weight with product code as a deterministic tie breaker. A includes the product reaching 80%, B runs through 95%, and C contains the rest. The economic view sums accepted quantity times original line price in GBP. It retains multiple-price days and excludes later reversals. Gross booked value is £6,510,603.30 before costs and cancellations.

| Class | SKUs by units | Unit share | SKUs by GBP | Value share |
| --- | ---: | ---: | ---: | ---: |
| A | 805 | 80.02% | 760 | 80.02% |
| B | 857 | 14.98% | 938 | 14.98% |
| C | 2,025 | 5.00% | 1,989 | 5.00% |

1,001 SKUs change class. Use volume for physical handling and gross value for reviewing commercial exposure. Neither ranking supplies margin or a service target.

![Leading products](eda/products.svg)
![Concentration curve](eda/abc.svg)

### Intermittency and history

For each product, ADI is the inclusive span between first and last observations divided by the number of positive days. CV² is sample variance divided by squared mean for positive sales sizes. These describe recorded orders. Unknown stockouts, inactive calendar dates and truncation at first and last sale can distort both measures. Median span is 270 days but the median number of observations is just 33. Median ADI is 5.13 days including singletons. Median CV² is 1.32 among 3,517 estimable products.

Use a weekly planning threshold for frequency and a standard deviation equal to the mean for variability. These are descriptive choices, not validated class boundaries.

| Training profile | CV² ≤ 1 | CV² > 1 |
| --- | ---: | ---: |
| Frequent, ADI ≤ 7 days | 479 | 1,535 |
| Sparse, ADI > 7 days | 890 | 613 |

The remaining 170 products have only one observation. An overlapping history flag identifies 1,058 SKUs with fewer than 12 positive days or a span below 84 days. This flags limited evidence across twelve weekly cycles. It does not remove these products. Recompute any eligibility rule using only the history at each forecast origin.

![Intermittency groups](eda/intermittency.svg)
![Observed spans](eda/coverage.svg)

## Missing observations and data limitations

Training contains 597,398 internal missing product days in 100,949 gaps. The median gap is two days, the upper quartile five and the longest 283. Of the missing product days, 155,276 occur when the entire catalog has no accepted record. The other 442,122 occur on dates with some other product observed. No recorded product day has zero units.

As a separate integrity check, summing all product spans and subtracting observations across the full snapshot reproduces 797,582 gaps. Of these, 197,198 (24.72%) coincide with catalog-wide absence. This check uses only keys and dates and does not enter training statistics or thresholds.

A missing line could mean no order, an unavailable item, reporting failure or a product outside its selling period. Future comparisons should keep an observation mask, distinguish catalog gaps and test the sensitivity of weekly booked totals to reporting assumptions. Never infer inventory from a sale gap. Do not use the last observed sale in the complete file to determine historical assortment eligibility.

## Outlier analysis and cancellations

The upper quartile plus 1.5 times the interquartile range is 37 units per product day. The 19,404 observations above it account for 2,200,956 units (60.79%). Removing the tail would discard much of the recorded business. The next largest individual lines after 74,215 contain 5,568, 4,300 and 4,000 units. No extreme is dropped from the primary analysis.

![Largest product days](eda/extremes.svg)

For manual review, screen lines of at least 3,000 units. Match a later C-prefixed line to a prior order with the same known customer, product, absolute quantity and price, using the last unmatched candidate in file order. This heuristic found candidate reversals for 74,215 and 3,114 units. Multiple identical orders can make the association ambiguous. No customer identifiers are exported.

| Alternative training accounting | Units | Interpretation |
| --- | ---: | --- |
| Gross accepted orders | 3,620,617 | Current target proxy |
| Omit just the largest matched line | 3,546,402 | Sensitivity only, would reduce January from 395,667 to 321,452 |
| Add recorded C-prefixed adjustments | 3,473,963 | 5,753 compatible-code lines totaling −146,654 units |
| Also include other negative adjustments | 3,328,379 | 945 further compatible-code lines totaling −145,584 units |
| Retain otherwise eligible repeats instead | 3,629,992 | 2,646 of 2,669 repeats add 9,375 units |

The adjustment scenarios use the date of the adjustment, exclude duplicate lines and require a supported stock code. They do not prove that the original order occurred in the same window. Non-C negatives can include accounting or stock corrections. The source cannot reliably distinguish a customer return after fulfillment from an administrative reversal. There is no unique invoice-line key to resolve all duplicates.

### Boundary audit outside the modeling windows

On 9 December 2011 the last recorded invoice time was 12:50. Across 37 observed training Fridays the median last time was 17:25 and the earliest was 15:44. The last day appears truncated, although the cause is unknown. The [Phase 2 audit](phase-2-audit.md) identified 80,995 units of 23843 at 09:15 and an equal cancellation at 09:27, both at £2.08. Their net effect is zero. This date was excluded before exploration.

## Prices

155,292 product days have a common known price. The distribution ranges from £0 to £295, with quartiles £1.25, £2.08 and £4.13, mean £3.32 and SD £5.30. There are 520 zero-price days. The line replay confirms 33,114 multiple-price days, or 17.58% of observations. Their daily price is blank. These days contain 44.15% of units, so a complete-case price analysis is selective.

![Single-price observations](eda/price.svg)

Pearson correlation between price and quantity on single-price days is −0.0215. The pooled figure mixes SKUs, wholesale order sizes and time periods. It cannot identify price elasticity. A price realized after booking is unavailable at prediction time. Use only historically known information or a documented advance price schedule in future work.

## Forecasting target and evaluation strategy

Use seven-day gross recorded orders per SKU as the initial planning proxy. A net-flow target would mix new orders and corrections to older transactions. A cancellation target would require its own timing and attribution rules. Unconstrained demand would require availability data and assumptions about lost sales. For any future net label, define a maturity delay and admit only adjustments known by that cutoff. Never retroactively alter features at an earlier forecast origin.

| Window | Inclusive dates | Role |
| --- | --- | --- |
| Training | 2010-12-01 – 2011-09-15 | This analysis only |
| Validation | 2011-09-16 – 2011-11-10 | Eight weekly origins or four 14-day / two 28-day windows |
| Final | 2011-11-11 – 2011-12-08 | Four weeks held for a frozen protocol |
| Excluded | 2011-12-09 | Boundary audit only |

## Recommendations for future phases

Agree on the reporting calendar before constructing labels. Report known-coverage and uncertain windows separately, include cold-start products and retain the reversal sensitivity comparison. The [protocol](temporal-protocol.md) requires expanding chronological windows and a locked final procedure. Weekly, fortnightly and four-week results must use comparable origins and report how many forecasts can be scored.

## Reproduction

From an installed checkout with the [approved ZIP and processed files](phase-2-audit.md) in place, run:

```sh
python -m smartsupply.eda
python -m pytest -q
```

The Python 3.12 command uses the standard library, streams invoice lines and retains sparse training records in memory. It regenerates the JSON evidence, calendar tables and eleven SVG files under `docs/eda/`. The text above is a reviewed interpretation. Local SKU profiles and order audit details stay under ignored `data/analysis/`. Use `--output` to compare a fresh export with the committed figures. No external download or notebook kernel is needed for the CLI or tests.
