# Does a routed forecast beat a four-week moving average?

## Executive summary and model card

**Keep MA28 as the planning reference.** Hybrid reduced validation mean absolute error (MAE) by 3.50% across eight weeks. On the four subsequent weeks it increased MAE by 1.83% and root mean squared error (RMSE) by 6.50%. It met three of the six required conditions. The largest deterioration came from routing mature, high-volume products to XGBoost.

The output is a point forecast of **gross units recorded per known SKU over the next seven calendar days**. A planner can use MA28 as a transparent research baseline. It multiplies the average over the last 28 calendar days by seven, shortening the history to the available span for newer items. It can miss bulk purchases and continue predicting them afterwards. Stockouts, subsequent cancellations, returns and fulfillment separate bookings from unconstrained demand, net sales and deliveries. These forecasts alone cannot authorize an order.

![Validation and final mean absolute error](evaluation/mae.svg)

## Evidence and timeline

The source is D. Chen (2015), [Online Retail](https://doi.org/10.24432/C5BW33), UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [audited daily-v2 transformation](phase-2-audit.md) preserves accepted gross quantities and aggregates them by product and date. The split is retrospective. Earlier integrity work inspected the whole workbook. Predictive selection used only the development prefix.

| Stage | Dates and evidence |
| --- | --- |
| Initial history | 1 Dec 2010 to 15 Sep 2011. Inner forecast origins on 11 Aug, 18 Aug and 8 Sep 2011. |
| Development validation | 16 Sep to 10 Nov 2011, eight expanding weeks. [Plan](model-evaluation-plan.md), [search](evaluation/search.json), [fit ledger](evaluation/fits.json) and [validation scores](evaluation/validation.json) at `ed39798`. |
| Freeze | Commit `fc07ff3caca2e5b0eb961e27599ed834995e0612` fixed [the procedure](evaluation/frozen.json), including runtime, inputs, source hashes and decision thresholds. |
| Final | 11 Nov to 8 Dec 2011, four consecutive weeks. [Scores and segments](evaluation/results.json) and [measured seconds](evaluation/timing.json). The potentially truncated 9 Dec was excluded. |

### How information was released

At each Thursday close, issue a forecast for every product seen to date, including dormant products. First appearances during a target week become eligible at the following close. Count calendar gaps after first observation as zero recorded units. Saturday silence is expected. Unexpected catalog silence makes a whole target week unscorable for every method. This proxy cannot detect partial outages. The six omitted **training origins** were 23 and 30 Dec 2010, 21 and 28 Apr, 26 May and 25 Aug 2011. All four final weeks passed.

Rebuild expanding weekly training examples from 2 Dec 2010. Features end at the example's own close. Labels sum the next seven dates and must end by the current fit date. Only release the next target after issuance. Completed earlier weeks may enter scheduled refits. Keep gross spikes intact. The procedure ignores future prices and reversals. Neither SKU codes nor eventual product lifetimes enter the estimators. The [temporal protocol](temporal-protocol.md) explains the reporting assumptions.

### Search, features and routing

All **46** logged development fits completed. The six full configurations at three origins used 18 fits. Four feature removals at the same origins used 12. The two locked models at eight validation origins used 16. The least pooled inner MAE within each family determined the configuration. The ledger records label cutoffs, parameters, row counts, exclusions, clipping and timings. All label cutoffs are at or before issuance. The two families used the same 10,879 inner cases per trial.

| Family | Settings in trial order | Inner MAE in the same order |
| --- | --- | --- |
| Ridge | Alpha 10, 1, **100** | 22.0241, 22.0904, **21.7863** |
| XGBoost | Depth / child weight 5/10, 3/10, **5/30** | 22.0798, 22.1847, **22.0768** |
| Ridge removals | Peak alone, month pair alone | 22.0591, 23.1233 |
| XGBoost removals | Peak alone, month pair alone | 22.0189, 22.2631 |

Removing the peak reduced XGBoost MAE by only 0.26% and increased RMSE from 68.8814 to 68.9994. Neither family met the 0.5% reduction and non-increasing RMSE rule for either removal. Both retained the same 20 inputs.

- Daily lags 1, 7, 14 and 28 relative to target start, trailing means over 7, 14, 28 and 56 days, 28-day population deviation, peak and active fraction.
- Days since last sale, inclusive age, average interval (ADI), squared coefficient of variation of positive sizes and its missing flag.
- Dynamic A and B volume indicators and the sine and cosine of target start month. Use available trailing history and zero for unavailable lags with age retained.

Ridge fits a fresh standardizer on each training fold. XGBoost uses CPU histogram trees, Poisson objective, fold training mean initialization, 100 trees, depth 5, minimum child weight 30, learning rate 0.08, L2 penalty 2, gain importance, seed 42 and one worker. Clip negative outputs to zero (1,708 Ridge outputs and zero XGBoost outputs in final scoring). Missing or nonfinite predictions fail the run.

**Hybrid** reuses forecasts without an additional fit. Below seven days of age both learners and Hybrid fall back to MA28. From day 7 through 28 Hybrid uses XGBoost. Older products use XGBoost only if in current class A with at least two positive dates and ADI at most seven days. Rank cumulative gross units through close, breaking ties by SKU. A starts below 80% prior cumulative share. ADI divides the inclusive first-to-last positive span by the number of positive dates. All remaining products use MA28. Seasonal repeats the last week or scales shorter history to seven days.

## Validation and final comparison

For errors defined as forecast minus recorded units, MAE averages absolute errors, RMSE takes the square root of mean squared errors and bias averages signed errors. WAPE is 100 times total absolute error divided by recorded units, undefined at zero volume. On a shared panel it ranks methods exactly as MAE does. Positive savings below mean lower MAE than MA28.

**Validation** covered 30,266 paired product-weeks and 1,188,551 units. The four candidate columns shared one label per key. Seasonal comes from the paired baseline reference. MA28 matched Phase 4. Only Hybrid met all six conditions, winning seven weeks. Ridge failed the gain, win count and two subgroup checks. XGBoost failed the win count and two subgroup checks.

| Method | MAE | RMSE | WAPE | Bias |
| --- | ---: | ---: | ---: | ---: |
| MA28 | 27.974 | 100.626 | 71.233% | −2.259 |
| Seasonal | 31.871 | 121.779 | 81.157% | −0.721 |
| Ridge | 28.056 | 97.749 | 71.444% | −1.076 |
| XGBoost | 27.617 | 98.094 | 70.326% | +0.233 |
| Hybrid | 26.993 | 98.751 | 68.738% | −2.025 |

**Final** covered 15,590 paired product-weeks, 710,592 units and 100% of eligible cases for each method. The five methods issued 77,950 forecasts. The 37 first appearances and 1,724 units booked in their debut weeks were outside the known catalog at issuance. No eligible zero or large observation was dropped.

| Method | MAE | RMSE | WAPE | Bias | MAE saved | Relative saved | Final MAE minus validation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MA28 | 27.271 | 130.726 | 59.831% | −1.951 | 0 | 0% | −0.702 |
| Seasonal | 30.728 | 169.315 | 67.415% | +0.059 | −3.456 | −12.67% | −1.143 |
| Ridge | 28.732 | 127.869 | 63.036% | +2.577 | −1.461 | −5.36% | +0.676 |
| XGBoost | 28.190 | 136.647 | 61.848% | +0.869 | −0.919 | −3.37% | +0.573 |
| Hybrid | 27.769 | 139.223 | 60.924% | −1.134 | −0.498 | −1.83% | +0.776 |

Ridge had the lowest final RMSE and Seasonal the smallest absolute bias. They remain descriptive comparators. Hybrid's WAPE fell 7.814 percentage points even as its MAE rose. Average units per case increased from 39.27 to 45.58. Comparisons across periods mix changes in scale and product composition.

[WAPE](evaluation/wape.svg) · [RMSE](evaluation/rmse.svg) · [Bias](evaluation/bias.svg) · [Phases 4–6 on validation only](evaluation/progression.svg)

### Frozen decision

The plan required all six conditions. A strict majority means five wins in eight weeks and three in four. Full paired coverage was a prerequisite.

| Check against MA28 | Observed final result | Pass |
| --- | --- | --- |
| At least 1% MAE reduction | 1.83% increase | No |
| At least three strict weekly MAE wins | Two | No |
| RMSE at most 101% | 106.50% | No |
| Absolute bias no higher | 1.134 vs 1.951 | Yes |
| Class C MAE at most 105% | 7.102 vs 7.113 | Yes |
| Sparse MAE at most 105% | 13.466 vs 13.663 | Yes |

## Stability and errors

| Thursday close | Training rows | Eligible | Units | MA28 MAE | Hybrid MAE | Hybrid bias |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 Nov | 139,284 | 3,881 | 192,543 | 26.188 | 26.169 | −5.211 |
| 17 Nov | 143,156 | 3,892 | 168,943 | 25.302 | 26.177 | +2.938 |
| 24 Nov | 147,041 | 3,901 | 156,586 | 25.459 | 26.966 | +4.809 |
| 1 Dec | 150,933 | 3,916 | 192,520 | 32.107 | 31.737 | −7.061 |

Hybrid was closer in 1,592 cases, farther in 2,055 and tied in 11,943 within 1e-9 units. Dropping each week in turn left its excess MAE between +0.161 and +0.789 units. The direction persisted across these checks. Repeated products, shared calendar shocks and overlapping training windows make independent-row confidence intervals inappropriate. Four late-year weeks cannot establish annual generalization.

![Paired weekly MAE](evaluation/weeks.svg)

[Recorded and predicted weekly totals](evaluation/totals.svg) can conceal offsetting errors. Hybrid's median absolute error was 3.75, P90 68.46, P95 115.01 and P99 322.36. Both MA28 and Hybrid missed by at least 500 units in 77 cases. The largest miss was shared. A forecast of 4.75 preceded 12,540 units, then the moving average carried the spike into the next week. This shared shock inflates RMSE for both. The three largest increases in squared error under Hybrid together accounted for 33.42 million of the net 35.76 million additional squared units, all on the mature A route. These are descriptive diagnostics after scoring.

Among 6,087 zero-booking cases MAE rose from 3.637 to 3.859. Among 211 cases with at least 500 booked units it rose from 457.590 to 494.890. These slices depend on outcomes and never enter eligibility or routing. [Error quantiles](evaluation/tails.svg)

### Where the routing rule changed the forecast

Hybrid used MA28 directly 11,908 times and as a short-history fallback 35 times. It used XGBoost 3,647 times. The 210 recent cases saved 20.68 total absolute units. The 3,437 mature frequent A cases added 7,784.42, raising their MAE from 78.760 to 81.025. The small gain on recent products could not offset those misses.

![Hybrid routes by case count and recorded volume](evaluation/routes.svg)

Reporting cohorts use information frozen on 15 September. Later entrants stay separate. These classes differ from the dynamic routing class. ABC uses 80% and 95% cutoffs. Sparse means ADI above seven. Variable means positive-size CV² above one. Below two positive dates frequency and variation are unknown. Short history means a span under 84 days or fewer than 12 positives. Age and gross volume bands use each origin. Rows across different dimensions overlap.

| Segment | Cases | MA28 MAE | Hybrid MAE |
| --- | ---: | ---: | ---: |
| A | 3,220 | 70.126 | 73.271 |
| B | 3,428 | 32.372 | 32.171 |
| C | 8,100 | 7.113 | 7.102 |
| Later entrants | 842 | 36.542 | 34.661 |
| Short history | 4,232 | 7.066 | 7.042 |
| Established | 10,516 | 34.660 | 35.559 |
| Frequent | 8,056 | 38.712 | 40.020 |
| Sparse | 6,012 | 13.663 | 13.466 |
| Frequent and variable | 6,140 | 44.100 | 45.931 |
| At least 1,000 prior units | 4,691 | 70.819 | 72.382 |

[ABC](evaluation/abc.svg) · [History](evaluation/history.svg) · [Frequency and variation](evaluation/pattern.svg) · [Cumulative volume](evaluation/volume_band.svg)

### Cost and model complexity

Measured seconds summed across four origins exclude data preparation, feature construction and reporting. Hybrid needs both MA28 and XGBoost, with the additional routing time shown separately. Four fits per learner were scheduled after the freeze, outside the 46 development fits.

| Method | Fit seconds | Inference seconds |
| --- | ---: | ---: |
| MA28 | 0 | 0.022785 |
| Seasonal | 0 | 0.017348 |
| Ridge | 0.278714 | 0.005039 |
| XGBoost | 7.141306 | 0.020714 |
| Hybrid routing only | 0 | 0.103699 |

The fixed rule made each decision auditable and reused the CPU fits. Only 34 usable weekly origins were available at the first validation fit. A recurrent network would add cost without evidence of a stable sequential signal. Defer deep learning. Any new selection, including revised routing thresholds, needs a new protocol and independent dates.

## Reproduction and integrity

Use the [pinned setup](machine-learning-forecasting.md#reproduce-locally) from the repository root. Exact replay requires the manifest runtime including CPython 3.12.16, NumPy 2.2.6, pandas 2.2.3, scikit-learn 1.6.1, SciPy 1.15.3 and XGBoost 2.1.4. The Intel Mac launcher sets the OpenMP path only for the child process. The first command redraws all 13 SVGs using public aggregates alone. The protocol command reads the manifest. The last three commands verify existing local evidence or publish matching aggregates without fitting.

```sh
python -m smartsupply.forecasting.final_charts
scripts/ml-python -m smartsupply.forecasting.final protocol
scripts/ml-python -m smartsupply.forecasting.experiment results
scripts/ml-python -m smartsupply.forecasting.final results
scripts/ml-python -m smartsupply.forecasting.final report
```

The original authorized operation was `final run --authorize <manifest-sha256>`. It refuses published results or an existing output directory. Detailed paired predictions remain under ignored `data/final/`. For a separately authorized exact reproduction with the pinned sales file, the following command writes to a new `data/replay/` and checks equality against the original results including the prediction digest. It performs eight fits. Timing is recorded separately. Never use replay to select another model.

```sh
scripts/ml-python -m smartsupply.forecasting.final replay --authorize f67257502d2c4a3859161376ac63ea90d5c31b27c11a411f03b729ddcce1638f
```

| Evidence | SHA-256 |
| --- | --- |
| daily-v2 sales | `dc9eb327208cf5d2d7711c75361e6bd76b55478723053d6920ce4386d7965899` |
| Validation results | `a236a46f9a7ea1558eb763a1fd54bde61c5576d41e958c2dff510cc412efc6d2` |
| Frozen procedure | `f67257502d2c4a3859161376ac63ea90d5c31b27c11a411f03b729ddcce1638f` |
| Final predictions | `b86b8a4c956e6a2001b7abaf6a2589bbefa6ee1a9fcd42e4db712e5194eb1177` |
| Final results | `4b808bd4618c21b6a788bad02da2e0abb0f1208281af5376af6c822ec5ecb494` |

## Future inventory questions

UCI supplies observed orders, dates, products, prices and reversals. It does not measure stock on hand, open purchase orders, replenishment delays, lost sales, holding costs or shortage costs. A future study could treat those inputs and a service-level target as explicit scenario parameters. Match the forecast horizon to lead time and review cadence. Estimate safety stock from historical lead-time errors available at each decision, accounting for correlated weeks. Compare service, shortages and holding cost under common scenarios. Obtain actual stock and fulfillment data before making operational claims. No inventory policy has been implemented.
