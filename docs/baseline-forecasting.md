# Seven-day baseline forecasts

**Validation only · UCI Online Retail · daily-v2 · 16 September to 10 November 2011**

Use **MA28** as the primary comparison for future experiments. It had the lowest pooled absolute and quadratic errors, the lowest median product MAE and the lowest MAE in six of eight weeks. Keep Seasonal as a second reference. It tracked total volume with less signed bias and did better on newly observed products. The best pooled WAPE was still **71.23%**. These errors would matter in a replenishment decision.

[Machine-readable results](baselines/metrics.json) · [Pre-validation protocol](temporal-protocol.md) · [Training analysis](exploratory-data-analysis.md)

## Target and availability

Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [audited daily-v2 transformation](phase-2-audit.md) supplies gross recorded units per product and calendar date. This analysis aggregates those units into weekly labels and reports forecast errors.

Let $y_{i,d}$ denote gross units recorded for SKU $i$ on calendar date $d$. At Thursday close $t$, predict a single quantity

$$Y_{i,t} = \sum_{h=1}^{7} y_{i,t+h}.$$

A label belongs to its **origin** and becomes available only at the end of day $t+7$, assuming immediate reporting. For any historical training example at origin $s$, require $s+7 \leq t$ before using its label at $t$. These baselines estimate levels directly from daily histories through $t$. They need no supervised training labels. Validation outcomes enter the next history only after their week closes.

The target measures booked order volume. Net sales would require a dated treatment of cancellations and returns. Fulfilled units require shipment records. Unconstrained demand would also require availability and lost-sales information. Neither exact fulfillment nor the counterfactual sales lost to stockouts can be identified here. A later cancellation never changes a primary label.

## Fixed design and coverage

- Expand history from 1 December 2010 through each origin. Initial training ends on 15 September 2011. Issue at eight Thursday closes from 15 September through 3 November, each followed by Friday through Thursday. The final validation label ends on 10 November.
- The loader verifies the full artifact SHA-256, then stops at the first date on or after 11 November without parsing its units. The sorted, pinned input is required. The four weeks through 8 December remain reserved. The truncated 9 December is excluded. No final forecasts, scores or product selection use those dates.
- Include every product observed by the origin, even after long inactivity. Start its daily grid on the first observation. Manufacture no pre-launch history. Unknown products cannot be enumerated from future orders. Count first appearances and their units separately after forecasts are fixed. Include each in every subsequent forecast.
- An absent line means zero **recorded units** on the grid. Inactivity, delisting, stockouts and reporting problems can look identical. Training had no Saturday records. Treat Saturday silence as expected, counting any actual bookings. Flag every other catalog-wide gap. The historical sensitivity copies the recorded value seven days earlier when available, without chaining fills or changing labels.
- Issue all forecasts before examining target coverage. Require at least one catalog line on each non-Saturday target date for the primary score. Flag a failed week for all methods, leave its primary labels blank and show as-recorded results separately. Activity is only a proxy for completeness. Partial outages remain possible.

| Origin | Target dates (2011) | Eligible SKUs | First appearances | Their units |
| --- | --- | ---: | ---: | ---: |
| Sep 15 | Sep 16–22 | 3,687 | 35 | 2,003 |
| Sep 22 | Sep 23–29 | 3,722 | 11 | 92 |
| Sep 29 | Sep 30–Oct 6 | 3,733 | 46 | 6,383 |
| Oct 6 | Oct 7–13 | 3,779 | 11 | 165 |
| Oct 13 | Oct 14–20 | 3,790 | 43 | 2,054 |
| Oct 20 | Oct 21–27 | 3,833 | 17 | 2,521 |
| Oct 27 | Oct 28–Nov 3 | 3,850 | 22 | 408 |
| Nov 3 | Nov 4–10 | 3,872 | 9 | 250 |

All eight windows had six active dates and a silent Saturday. Across 3,872 distinct forecast products, each method scored all 30,266 eligible product-weeks. They cover 1,188,551 of 1,202,427 gross units (98.85%). The remaining 13,876 units belong to 194 first appearances. Eligibility coverage and volume coverage answer different questions.

## Methods

Each model takes the same immutable daily tuple $x_1,\ldots,x_n$ ending at the origin and returns one nonnegative, unrounded weekly total. An empty history is ineligible. For $k$ days define $m=\min(k,n)$ and $A_k=7\sum_{j=n-m+1}^{n} x_j/m$. Smoothing uses fixed $\alpha=0.1$ with no search.

| Method | Seven-day forecast | Interpretation and limitation |
| --- | --- | --- |
| Naive | $7x_n$ | Responds immediately. Repeats Thursday on every weekday. |
| Seasonal / MA7 | $A_7$ | Replaying the previous week gives exactly the MA7 total. With fewer than seven days both use the same scaled available mean. Count once. |
| MA14, MA28 | $A_{14}$, $A_{28}$ | Two or four weeks smooth bursts at the cost of slower adaptation. Short histories can amplify a launch order. |
| Mean | $A_n$ | Uses every day since first appearance. Old spikes persist. |
| SES | $7L_n$, where $L_1=x_1$ and $L_j=L_{j-1}+\alpha(x_j-L_{j-1})$ | Updates even on silent days. Can react strongly to the latest burst. |
| Croston | $7z/p$ | Separates positive size from time between events. Estimates stay fixed during silent runs. |
| SBA | $(1-\alpha/2)7z/p$ | Shrinks Croston by 5% to test sensitivity to upward bias. Can undershoot stable items. |

For Croston and SBA, initialize $z$ with the first positive quantity and $p$ with its one-based day index. On each later positive date with size $q$ and elapsed days $a$ since the previous positive, update $z\leftarrow z+\alpha(q-z)$ and $p\leftarrow p+\alpha(a-p)$. With no positives return zero. Starting at the first record usually gives an initial interval of one. This can overstate early rates on sparse series.

## Paired validation results

For $N$ scored product-weeks define $e=\hat Y-Y$. MAE is $\sum |e|/N$, RMSE is $\sqrt{\sum e^2/N}$, bias is $\sum e/N$ and WAPE is $100\sum |e|/\sum Y$. Positive bias means overforecasting. All unit errors refer to one product-week. Equal panels give MAE and WAPE the same ranking. RMSE emphasizes large misses. A zero denominator yields a null WAPE. Empty slices have null metrics. Missing, negative or nonfinite predictions fail the run. Zero outcomes remain in the panel.

| Method | MAE | RMSE | WAPE | Bias | Predictions | Coverage | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Naive | 56.51 | 334.91 | 143.89% | +19.48 | 30,266 | 100% | 0.0163 |
| Seasonal / MA7 | 31.87 | 121.78 | 81.16% | −0.72 | 30,266 | 100% | 0.0195 |
| MA14 | 29.22 | 107.40 | 74.40% | −1.03 | 30,266 | 100% | 0.0287 |
| **MA28** | **27.97** | **100.63** | **71.23%** | −2.26 | 30,266 | 100% | 0.0319 |
| Mean | 30.72 | 109.56 | 78.23% | −6.72 | 30,266 | 100% | 0.0628 |
| SES | 29.60 | 107.77 | 75.37% | +1.66 | 30,266 | 100% | 0.3692 |
| Croston | 36.54 | 184.45 | 93.05% | +6.30 | 30,266 | 100% | 0.4004 |
| SBA | 35.59 | 177.73 | 90.64% | +4.02 | 30,266 | 100% | 0.4105 |

Local x86_64, CPython 3.12.16, one run. Each timer sums the primary prediction loop including output checks and storage over eight origins. Shared preparation and sensitivity passes are excluded from those columns. Wall time from loading through scoring and writing metrics was 8.124 seconds, excluding plotting. Timings vary with the machine and load.

MA28 led RMSE in seven windows. SES led both errors at the September 29 origin and MA14 led MAE on October 6. MA28's median per-product MAE was 5.53 units, well below its pooled 27.97. It missed by at least 500 units in 153 product-weeks. Portfolio totals can conceal offsetting errors.

![Weekly totals on eligible products](baselines/weekly.svg)
![Errors and median product MAE](baselines/errors.svg)
![Weekly WAPE](baselines/windows.svg)
![Absolute errors by magnitude](baselines/distribution.svg)
![Signed error](baselines/bias.svg)

## Which products are hard to forecast?

Freeze [training profiles](exploratory-data-analysis.md) on September 15. Rank by gross units, then SKU. Assign A, B and C by cumulative share before each product at 80% and 95%. Compute ADI as calendar span from first through last record divided by positive dates. CV² is positive-size sample variance divided by squared positive mean. Frequent means ADI ≤ 7 days, stable means CV² ≤ 1. Fewer than two positives leaves both classes unknown. Short means span under 84 days or fewer than 12 positives. Entrants remain separate after their first week. All groupings overlap across dimensions.

| MA28 slice | Product-weeks | Gross units | MAE | WAPE | Bias |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 6,440 | 766,665 | 79.53 | 66.81% | −7.22 |
| B | 6,856 | 246,261 | 25.07 | 69.79% | −4.61 |
| C | 16,200 | 124,231 | 6.17 | 80.48% | −1.34 |
| Entrants | 770 | 51,394 | 81.34 | 121.87% | +40.83 |
| Frequent | 16,112 | 990,359 | 41.08 | 66.83% | −4.34 |
| Sparse | 12,024 | 146,151 | 10.06 | 82.80% | −2.52 |
| Stable | 10,952 | 174,779 | 10.51 | 65.84% | −2.04 |
| Variable | 17,184 | 961,731 | 38.86 | 69.44% | −4.53 |
| Unknown frequency and variation | 1,360 | 647 | 0.84 | 175.83% | +0.30 |
| Short | 8,464 | 108,457 | 8.13 | 63.43% | −0.46 |
| Established | 21,032 | 1,028,700 | 34.01 | 69.53% | −4.56 |

Large absolute misses concentrate in A. Small denominators magnify WAPE for rarely observed products. Among sparse products SBA reduced Croston WAPE from 112.36% to 110.88%, still above MA28. Frequent stable products reached 59.38% with MA28 versus 87.77% for sparse stable products. For entrants, Seasonal had the lowest MAE (75.79) and Mean the lowest RMSE. The pooled result does not establish a universal policy.

![WAPE by initial ABC class and entrants](baselines/abc.svg)

The first SKU by code from each sparse training class illustrates how a burst and a long silent spell affect estimates. Selection uses training classes alone.

![Intermittent product 10080](baselines/sku-10080.svg)
![Intermittent product 10123C](baselines/sku-10123C.svg)

## Sensitivity and limitations

- **Absence.** Of 30,266 eligible cases, 12,960 had no product row. MA28 had MAE 3.44 and undefined WAPE on those zero-volume weeks. The other 17,306 accounted for all 1,188,551 units, with MAE 46.35 and bias −6.53. These are retrospective diagnostics only. Removing inactive products would change the question.
- **Catalog gaps.** All origins had the same 16 unexpected silent historical dates. Substituting previous-week records on those dates changed MA28 MAE to 28.01, RMSE to 100.61, WAPE to 71.31% and bias to −2.00. This modest difference cannot establish that the feed was complete.
- **Reversals.** The [training audit](exploratory-data-analysis.md) matched the January 18 order for 74,215 units of 23166 to a cancellation 16 minutes later. Both events were known before every origin. Subtracting just this line in a separate history, keeping all labels and groups fixed, changed Mean MAE from 30.72 to 30.21 and RMSE from 109.56 to 104.73. Its bias worsened to −7.24. MA28 was unchanged because January lay outside its windows. The 80,995-unit order and reversal for 23843 on December 9 are documented in the prior audit and outside this experiment. No primary records were altered or removed.
- **Scope.** Eight consecutive autumn weeks share much of their expanding histories. They provide limited evidence about other seasons or retailers. The dataset has no reporting latency, inventory or product launch calendar. Treat new arrivals and error tails as explicit risks.

## Reproduce and inspect

Use the [development setup and full data preparation](../README.md) at the repository root. The standard library suffices for this dataset. No random sampling or additional dependencies are involved.

```sh
python -m smartsupply.forecasting forecast --origin 2011-09-15 --product 23166
python -m smartsupply.forecasting backtest
python -m smartsupply.forecasting scores
python -m smartsupply.forecasting inspect --product 23166
python -m smartsupply.forecasting report
```

The first command returns MA28 of 68 units. Use `--root PATH` before the subcommand for a different data directory. Use `report --output PATH` to regenerate the figures and JSON away from the tracked evidence.

The [forecasting package](../src/smartsupply/forecasting/) separates origin-bounded histories, pure model callables, issuance, label attachment, scoring and rendering. A callable takes one immutable daily history and returns one weekly total. Future models can prepare state at an origin using the same closed history boundary. Their outputs must satisfy the same panel and scoring checks.

Local files under `data/baselines/` remain outside Git.

- `predictions.csv` contains 242,128 rows keyed by `product_id`, `forecast_origin`, `horizon_days` and `model`. ISO `target_start` and `target_end` are inclusive. `predicted_units` is the point estimate and `actual_units` the scoreable label. `recorded_units`, `reporting_ok` and `has_row` retain the observed total and evidence flags. `gap_sensitivity` and `reversal_sensitivity` are alternative predictions.
- `products.csv` contains each product's count, volume and errors per method. `metrics.json` includes the fold manifest, group scores, sensitivity panels, hashes and parameters. Its [published copy](baselines/metrics.json) provides denominators for every comparison.
- `run.json` records Python and package versions, machine, source hashes, metrics hash and local timings. The results commands check the metrics and both CSV hashes before reading. Compare a clean rerun with the published JSON and SVGs. Runtime measurements are intentionally separate.

## Recommendation for Phase 5

After approval, compare candidates against MA28 and Seasonal using exactly these origins and eligible keys. Fit preprocessing within each origin and restrict every supervised label to a completed horizon. Check launch-week behavior, error tails, absolute error and systematic underforecasting together. Require evidence across weeks before adopting added complexity. Keep the final four weeks sealed until the procedure is frozen.
