# Phase 6A · Model evaluation plan

**Historical plan.** The authorized development run and [final comparison](model-evaluation.md) are recorded separately. The [temporal protocol](temporal-protocol.md) remains in force. No final outcomes informed this plan.

## Decision and evidence

Can one global model or a simple routing rule lower absolute error without materially increasing large misses or bias? Keep the seven-calendar-day gross booked-unit target. Inventory availability, fulfillment and lost demand remain unknown.

[Phase 5 validation](ml/metrics.json) covers the same 30,266 product-weeks and 1,188,551 units for each method.

| Method | MAE | RMSE | WAPE | Bias |
| --- | ---: | ---: | ---: | ---: |
| MA28 | 27.974 | 100.626 | 71.233% | −2.259 |
| Ridge | 28.094 | 97.055 | 71.541% | −0.589 |
| XGBoost | 27.630 | 98.049 | 70.360% | +0.294 |

XGBoost reduced MAE by 1.23% but beat MA28 in only four of eight weeks. MA28 was closer in 21,383 cases. XGBoost helped class A (76.40 vs 79.53 MAE) and entrants (70.47 vs 81.34), while class C worsened (7.08 vs 6.17). Ridge led on RMSE and entrants but needed 4,034 negative predictions clipped. Investigate smoother trees, linear regularization and protection against excess forecasts on intermittent products. The eight weeks motivated these hypotheses and are development evidence, never a fresh test.

## Data boundary

- Use the pinned daily-v2 snapshot and sales hashes in the [Phase 5 manifest](ml/metrics.json). At Thursday close t, use observations through t and training labels only where target end is at most t. Generate each historical row from its own prefix. Fit scaling and all learned transformations from scratch inside each fold.
- Reuse the [Phase 5 contract](machine-learning-forecasting.md) for calendar weeks running Friday through Thursday, missing days, catalog gaps, clipping and weekly training origins from December 2, 2010. Zero represents no recorded units. Preserve gross spikes and ignore subsequent reversals. Exclude incomplete training labels. Issue before checking target activity. Flag incomplete validation weeks for every candidate together and halt selection if the approved panel cannot be reproduced.
- Forecast every previously observed SKU, including inactive items. Use MA28 scaled to available history below seven calendar days of age. Report first appearances and their units separately. Fail on missing or nonfinite predictions. Retain the frozen September 15 cohorts for outer reporting only.

## Bounded historical experiments

Use three expanding inner origins in 2011. August 11 predicts August 12–18, August 18 predicts August 19–25 and September 8 predicts September 9–15. All labels close by the initial training cutoff. August 25 has a known reporting gap in its target week. Use the same inner keys for every variant. Implement a development-only path for earlier Thursdays while retaining the existing final-date guard.

Use seed 42, one CPU thread, no early stopping, random splits or adaptive search. Cache immutable origin tables. Inherit all unspecified [Phase 5 settings](temporal-protocol.md), including Ridge standardization and XGBoost CPU histogram Poisson loss initialized from the fold label mean.

| Family | Reference | Alternative 1 | Alternative 2 |
| --- | --- | --- | --- |
| Ridge | alpha 10 | alpha 1 | alpha 100 |
| XGBoost | depth 5, child weight 10 | depth 3, child weight 10 | depth 5, child weight 30 |

1. Compare these six configurations with all 20 features. Within each family choose lowest pooled inner MAE. Break exact ties by lower RMSE, then table order.
2. For each family winner compare two independent removals against its cached full fit. Drop max_28 to test redundancy with std_28 (initial correlation 0.9845). Separately drop month_sin and month_cos to test calendar dependence with under one annual cycle. Keep mean_28 and mean_56 as strong signals. Keep a reduced set only if it cuts pooled MAE by at least 0.5% and does not increase RMSE. If both qualify, choose lower MAE, then fewer features. No combined removals.
3. Lock one specification per family. Budget 18 search fits plus 12 ablation fits. Refit these two specifications at eight outer origins (16 fits). Routing reuses predictions. Cap development at 46 supervised fits, with no additional trials after inspecting results. Stop and report failed checks or an exhausted budget.

## One fixed routing hypothesis

At each close, rank known products by cumulative recorded units through that close, descending with SKU tie-breaks. Class A starts below 80% cumulative share before the item. Compute ADI over the inclusive first-to-last observed span divided by positive dates, using only that prefix.

- Below seven days of age use MA28. For ages 7–28 days use XGBoost to test whether shared histories help early sales.
- For older items use XGBoost only for class A with at least two positive dates and ADI at most seven days. Route all others, including unknown frequency, to MA28.

Age is a reproducible proxy for a recent launch. It differs from membership in the retrospective entrant group. Record each route, its reason and volume. Never use target-week silence, realized volume, future class, eventual lifetime or future errors to route. Do not optimize the cutoffs. Test that changing later records leaves earlier inputs, membership, routes and predictions unchanged.

## Selection before final evaluation

Compare locked Ridge, XGBoost and the routed policy to MA28 on the eight September 15–November 3 origins. Recompute metrics from saved predictions joined by SKU, origin and target dates. Require unique keys, identical labels, 100% coverage and the original MA28 metrics within 1e-9. Use pooled product-week MAE as primary. WAPE has the same ordering on this panel and is undefined for zero volume.

Proposed engineering thresholds, fixed before running these experiments, reflect a preference for simplicity. They are not estimated business costs. A challenger must meet **all** conditions against MA28.

- Reduce pooled MAE by at least 1% and win strictly on weekly MAE in at least five of eight weeks.
- Keep pooled RMSE at or below 101% of MA28 and absolute pooled bias at or below MA28's.
- Limit MAE deterioration to 5% in each of frozen class C and sparse products.

If none qualify, retain MA28. Among qualifiers within 0.1% of the lowest qualifying MAE, prefer lower RMSE, then smaller absolute bias, then Ridge, XGBoost, routing in that order. Report paired wins, losses and ties, leave-one-week-out MAE differences, segment errors, quiet weeks, large totals, clipping, fallbacks and CPU timings. Treat overlapping histories and eight weeks as limited evidence. Do not claim significance from independent SKU-week assumptions.

## Final evaluation as planned before access

Before opening the holdout, commit the chosen policy, comparator, hashes, versions, seed, features, parameters, training schedule, eligibility, metrics and failure rules. Verify temporal mutation tests and repeatability. Keep final access separate from development commands.

Run one chronological evaluation of the frozen choice and MA28 (once if identical). Origins November 10, 17, 24 and December 1 cover November 11–December 8, 2011. Issue each week before releasing its outcomes. Earlier closed weeks may enter scheduled refits only. Never retune, switch policy or rerun selection after seeing final results. Exclude December 9. Flag failed reporting weeks uniformly, leave primary labels missing and report as-recorded results separately. An incomplete panel makes the final comparison inconclusive.

Publish the observed paired differences even if unfavorable, per-week metrics, coverage, cold starts, residuals, runtime and a model card. Keep detailed rows local.

## Deep learning decision

Defer PyTorch and LSTMs. The first fit has only 34 usable weekly origins despite many product rows. Eight development weeks and small, uneven gains give little support for extra training cost. Reconsider only with longer histories, a specific sequential signal missed by tabular models, an independent evaluation period and a separate compute budget.

## Development CLI

From the repository root with the Phase 5 environment active, preview the fixed schedule without opening any data. Only the second command performs fits. The original run has already taken place. Use the results command for inspection. The third command verifies saved artifact hashes and prints the selection without refitting.

```sh
scripts/ml-python -m smartsupply.forecasting.experiment plan
scripts/ml-python -m smartsupply.forecasting.experiment run
scripts/ml-python -m smartsupply.forecasting.experiment results
```

The runner accepts only the pinned development prefix and fixed schedules. It has no final evaluation command. Under the ignored `data/evaluation/` directory, `fits.json` logs attempts, settings, label cutoffs and timings. `search.json` records inner scores and locked specifications. `predictions.csv` shares a single label and key across all four forecast columns. `results.json` records the checks, metrics, environment and hashes. An existing output directory blocks repeat execution, including after an interruption. Inspect the ledger and account for attempted fits before any recovery. Never restart to obtain a better result.
