# Can supervised learning improve weekly forecasts?

**Phase 5 · Paired validation on UCI Online Retail · 16 September to 10 November 2011**

XGBoost reduced mean absolute error from 27.97 to 27.63 units per product-week compared with MA28. The reduction of **0.34 units (1.23%)** came from large gains on a minority of cases. MA28 was closer in 21,383 of 30,266 cases. Ridge minimized quadratic error. Keep MA28 in contention and investigate the cost of overforecasting inactive products before making a selection.

[Paired scores and folds](ml/metrics.json) · [Measured runtimes](ml/timing.json) · [Baseline report](baseline-forecasting.md) · [Predeclared protocol](temporal-protocol.md)

## Target and experiment

Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [audited daily-v2 pipeline](phase-2-audit.md) transforms invoice lines into daily gross booked units. We aggregate these units over the next seven calendar days for each product known at Thursday close. Orders can subsequently be canceled. Fulfillment, inventory availability and unconstrained demand are unobserved.

Training begins December 1, 2010. The first forecast uses data through September 15, 2011. Eight Thursday origins each predict the following Friday through Thursday. The loader checks the complete file hash and stops before reading any units on or after November 11. November 11 through December 8 stay reserved for Phase 6. December 9 remains excluded.

### What the learner can see

Each example carries `product_id`, `forecast_origin`, `target_start`, `target_end`, 20 numeric features and, once known, `actual_units`. For training origin $s$ and inference origin $t$, require $s+7 \leq t$. The table for $t$ contains no outcome column. SKU identifies rows and never enters a model.

- Historical examples follow the same Thursday cadence, starting December 2, 2010. The supervised generator releases each week's labels only after the horizon closes. Earlier validation weeks can enter later fits. No random cross-validation or internal early stopping is used.
- Keep every previously seen SKU, including inactive ones. Absent days after first sighting contribute zero booked units. A silent Saturday is expected. Skip a historical label week if any other day has no catalog activity. Six historical weeks failed this proxy. Their recorded transactions remain available in subsequent histories. The manifest lists excluded origins. A failed validation week stops the paired comparison.
- A supervised example needs at least seven calendar days of history including the first observation. Younger products receive the exact Phase 4 MA28 fallback. Unknown products enter after first observation. Their first-week volume (13,876 units) remains outside the common panel. No future order determines who gets a forecast.
- Train one global estimator across products per origin. This pools sparse histories and requires eight fits per method. Products with more eligible weeks contribute more examples. No product-specific parameters or sample weights are fitted.

| Close in 2011 | Complete training weeks used | Fit rows | Eligible | MA28 fallbacks | MA28 MAE | XGBoost MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sep 15 | 34 | 109,187 | 3,687 | 15 | 27.66 | 27.86 |
| Sep 22 | 35 | 112,859 | 3,722 | 32 | 24.39 | 25.09 |
| Sep 29 | 36 | 116,549 | 3,733 | 6 | 28.43 | 28.80 |
| Oct 6 | 37 | 120,276 | 3,779 | 37 | 28.98 | 28.69 |
| Oct 13 | 38 | 124,018 | 3,790 | 11 | 26.91 | 24.67 |
| Oct 20 | 39 | 127,797 | 3,833 | 35 | 29.39 | 30.53 |
| Oct 27 | 40 | 131,595 | 3,850 | 13 | 28.02 | 26.34 |
| Nov 3 | 41 | 135,432 | 3,872 | 20 | 29.88 | 29.01 |

Fit rows overlap across expanding windows. They should never be summed as independent examples. Each fold's latest training label ended on its forecast origin.

## Feature contract

All historical features use data through that row's own close. Calendar features use the known start date. No realized future price, future segment, cancellation lookup or centered window is used.

| Inputs | Availability and meaning |
| --- | --- |
| `lag_1`, `lag_7`, `lag_14`, `lag_28` | Days before the first target day. Lag 1 is Thursday's quantity. An unavailable lag encodes zero with age supplied separately. |
| `mean_7`, `mean_14`, `mean_28`, `mean_56` | Daily rate over the last available days up to each width. No padding before first observation. Capture recent and longer levels. |
| `std_28`, `max_28`, `active_28` | Population standard deviation, peak units and proportion of positive dates in the available trailing 28 days. Capture bursts and activity. |
| `since_sale`, `age` | Elapsed days since the last positive day and inclusive calendar age since first sighting. If never positive, use age for elapsed days. |
| `adi`, `cv2`, `cv2_missing` | Calendar span between first and last observations inclusive divided by positive dates, and sample variance of positive sizes divided by squared mean. Missing CV² is encoded as zero plus a flag. ADI is zero without positives. The gap since last activity is modeled separately. |
| `abc_a`, `abc_b` | Rank cumulative gross volume at the row's own origin. A and B use pre-item cumulative shares below 80% and 95%, respectively, with C as the reference. |
| `month_sin`, `month_cos` | Sine and cosine of the target month's angle on a 12-month cycle. A short history cannot establish annual seasonality. |

The retrospective evaluation cohorts remain frozen on September 15 with later entrants separate. Applying those same frozen classes to earlier training features would leak information. The weekly sum duplicates seven times the weekly mean for model-eligible products. The weekday is constant. A silent Saturday usually makes the recent minimum zero. ADI and CV² carry the information underlying the intermittency thresholds.

## Models and compute budget

These configurations were recorded in commit `6211863` before scoring. No tuning on validation or choice among multiple runs was performed. Use one CPU thread and seed 42 for randomized routines. Rebuild all estimators independently at each close.

| Method | Configuration and rationale |
| --- | --- |
| Ridge | StandardScaler fitted only to training rows, then Ridge with alpha 10. Linear reference on raw weekly units. |
| Random Forest | 32 squared-error trees, depth 10, minimum leaf 12, 70% of features per split and bootstrap samples of 65% of rows. Bound training cost and tree size. |
| HistGB | Poisson loss, 80 iterations, learning rate 0.06, 15 leaves, minimum leaf 40, L2 of 2. Disable early stopping to avoid a random internal split. |
| XGBoost | CPU histogram trees, `count:poisson`, 100 rounds, depth 5, learning rate 0.08, minimum child weight 10, L2 of 2. Initialize the base score with each training fold's label mean. |

Poisson objectives support nonnegative counts and zero outcomes. They optimize a mean under a deviance loss and do not establish that order volumes follow a Poisson distribution. Reject nonfinite forecasts. Clip negative estimates at zero before scoring. Only Ridge required clipping (4,034 forecasts). Keep fractional point estimates. Each learner made 30,097 direct forecasts and used 169 fallbacks. Each of the six methods covers 100% of eligible cases.

## Paired validation

Every row below covers **30,266 product-weeks and 1,188,551 units**. Errors use predicted minus recorded units. MAE averages absolute errors, RMSE takes the square root of the mean squared error, bias averages signed errors and WAPE divides total absolute error by total recorded volume. A zero denominator yields null. Positive improvement means lower MAE than MA28. WAPE and MAE rank methods identically on this panel.

| Method | MAE | RMSE | WAPE | Bias | MAE saved vs MA28 | Relative reduction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MA28 | 27.974 | 100.626 | 71.233% | −2.259 | — | — |
| Seasonal | 31.871 | 121.779 | 81.157% | −0.721 | −3.897 | −13.93% |
| Ridge | 28.094 | **97.055** | 71.541% | −0.589 | −0.121 | −0.43% |
| Random Forest | 28.041 | 97.751 | 71.404% | +1.580 | −0.067 | −0.24% |
| HistGB | 27.933 | 99.663 | 71.131% | +0.611 | +0.040 | +0.14% |
| XGBoost | **27.630** | 98.049 | **70.360%** | +0.294 | +0.343 | +1.23% |

XGBoost reduced WAPE by 0.874 percentage points and RMSE by 2.577 units against MA28. It improved on Seasonal by 4.240 units of MAE. Compared with MA28, it won 8,714 cases, tied 169 and lost 21,383 (absolute-error tolerance of 1e-9 units). It won four of eight weekly MAE comparisons. Gains in a few weeks and on high-volume products outweighed many small misses.

![Absolute, quadratic and relative errors](ml/errors.svg)
![Validation WAPE by origin](ml/windows.svg)
![Weekly totals for MA28, Ridge and Forest](ml/weekly.svg)
![Weekly totals for Seasonal and boosting](ml/boosting.svg)
![Absolute error distribution](ml/distribution.svg)

## Where the difference comes from

The following slices overlap across dimensions. Entries are MAE in units per product-week. For each slice, [metrics.json](ml/metrics.json) contains the denominator, volume and all four metrics for every method. See the [training profiles](exploratory-data-analysis.md) for definitions.

| Slice | Cases | MA28 | Seasonal | Ridge | Forest | HistGB | XGBoost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 6,440 | 79.53 | 92.87 | 76.85 | 78.15 | 78.03 | 76.40 |
| B | 6,856 | 25.07 | 28.85 | 26.17 | 25.75 | 25.71 | 25.57 |
| C | 16,200 | 6.17 | 6.81 | 7.68 | 7.05 | 6.93 | 7.08 |
| Entrants | 770 | 81.34 | 75.79 | 67.07 | 71.07 | 70.70 | 70.47 |
| Frequent | 16,112 | 41.08 | 47.86 | 40.88 | 41.04 | 41.09 | 40.43 |
| Sparse | 12,024 | 10.06 | 11.13 | 11.55 | 10.86 | 10.54 | 10.67 |
| Unknown frequency | 1,360 | 0.84 | 0.89 | 0.86 | 1.51 | 1.64 | 1.73 |
| Frequent, stable | 3,832 | 20.92 | 24.10 | 22.01 | 21.83 | 21.93 | 21.82 |
| Frequent, variable | 12,280 | 47.37 | 55.28 | 46.77 | 47.04 | 47.06 | 46.24 |
| Sparse, stable | 7,120 | 4.90 | 5.43 | 6.74 | 5.76 | 5.63 | 5.83 |
| Sparse, variable | 4,904 | 17.56 | 19.41 | 18.53 | 18.28 | 17.67 | 17.69 |
| Stable | 10,952 | 10.51 | 11.96 | 12.08 | 11.38 | 11.34 | 11.43 |
| Variable | 17,184 | 38.86 | 45.04 | 38.71 | 38.83 | 38.68 | 38.09 |
| Short history | 8,464 | 8.13 | 8.88 | 8.44 | 8.61 | 8.74 | 8.72 |
| Established | 21,032 | 34.01 | 39.52 | 34.58 | 34.29 | 34.09 | 33.67 |
| Fewer than 12 positive dates at close | 7,592 | 7.35 | 7.03 | 7.04 | 7.33 | 7.29 | 7.42 |
| No target record | 12,960 | 3.44 | 3.02 | 6.21 | 5.32 | 4.84 | 5.07 |
| At least 500 recorded units | 292 | 569.51 | 598.61 | 586.40 | 565.28 | 594.27 | 584.05 |
| Fallback | 169 | 152.65 | 152.65 | 152.65 | 152.65 | 152.65 | 152.65 |
| Supervised estimate | 30,097 | 27.27 | 31.19 | 27.39 | 27.34 | 27.23 | 26.93 |

Class A saved 20,151 absolute-error units with XGBoost relative to MA28. Entrants saved 8,376. B and C added 3,463 and 14,675, respectively. The 10,388-unit net reduction is sensitive to portfolio composition. Within entrants, Ridge achieved the lowest MAE. Excluding fallback rows as a diagnostic only, XGBoost MAE was 26.93 versus MA28's 27.27. The 169 fallback cases alone had MAE 152.65 and 10,139 gross units.

![WAPE by volume tier](ml/abc.svg)
![Frequency and variability](ml/pattern.svg)
![History and entrants](ml/history.svg)

### Bursts, reversals and inactivity

- The 292 product-weeks with at least 500 units accounted for 265,891 units. Forest had the lowest MAE on these weeks, 565.28 versus 569.51 for MA28 and 584.05 for XGBoost. This threshold describes realized weekly totals and cannot be used at issuance.
- The [known 74,215-unit order and reversal](exploratory-data-analysis.md) for 23166 occurred on January 18. Its first eligible training row was January 27. The order affects historical features but falls before that product's first supervised target. On its eight validation weeks (489 units), MA28 had MAE 33.63 and XGBoost 51.71. This single-product comparison cannot isolate the effect of the reversal. No cancellation was applied retroactively. The December 9 order for 23843 falls outside the experiment.
- On the 12,960 weeks without a product record, Seasonal had MAE 3.02, MA28 3.44 and XGBoost 5.07. All these cases remain in pooled metrics. Their separate WAPE is undefined. Extra positive forecasts during long quiet spells could increase inventory exposure.

## What the models use

![Feature diagnostics](ml/importance.svg)

The chart averages each diagnostic across the eight origins with equal fold weights. Different methods have different scales.

- **Ridge.** The largest standardized coefficients were trailing deviation (−397.23 units per standard deviation), 28-day mean (+232.28) and peak (+188.69). In the initial training table, deviation and peak had Pearson correlation 0.9845. The 28- and 56-day means correlated at 0.9261. Large opposing coefficients are sensitive to these overlaps. They should not be read as isolated economic effects.
- **Forest.** The 56- and 28-day means contributed 52.45% and 19.43% of normalized impurity reduction. Importance can favor inputs with more candidate splits.
- **XGBoost.** The same means contributed 63.72% and 16.35% of normalized gain. The two longer histories appear more informative to these trees than a single recent day.
- **HistGB.** After prediction, shuffle each column once within each validation week on model-issued rows only. Permuting the 28- and 56-day means increased MAE by 8.06 and 7.64 units on average. This is a fixed-seed diagnostic with one repeat. A calendar value common to an entire week cannot vary in this test. Correlated inputs can substitute for each other.

These associations motivate a future ablation. They do not prove causation or that any one input explains the difference between methods.

## Runtime and reproducibility

One Intel x86_64 run with CPython 3.12.16 at revision `ebcdd56` took 122.126 seconds including preparation, diagnostics and scoring through metric export. Plotting is separate. The host also performed other validation work. These are elapsed times for this run, with no promise of equal speed elsewhere.

| Method | Fit across eight origins (s) | Inference across eight origins (ms) |
| --- | ---: | ---: |
| MA28 | — | 33.20 |
| Seasonal | — | 18.90 |
| Ridge | 0.508 | 10.00 |
| Forest | 73.029 | 90.33 |
| HistGB | 10.951 | 91.75 |
| XGBoost | 12.059 | 46.28 |

Fit includes Ridge scaling. Inference times include output handling. Baseline loops operate on prepared histories and ML estimators consume prepared arrays with precomputed fallback values. Shared input construction, training-table generation, feature diagnostics and file I/O are excluded from these columns. Use the complete elapsed time for budgeting.

![Measured CPU times](ml/timing.svg)

### Reproduce locally

Start from an activated Python 3.12 environment with the [project installed](../README.md) and the audited daily-v2 file in place. The [ML requirements](../requirements-ml.txt) pin NumPy 2.2.6, pandas 2.2.3, SciPy 1.15.3, scikit-learn 1.6.1 and XGBoost 2.1.4. Linux uses the CPU wheel. Joblib 1.5.1 supports optional local serialization.

```sh
python -m pip install --only-binary=:all: -r requirements-ml.txt
python -m pip check
scripts/ml-python -m pytest -q
scripts/ml-python -m smartsupply.forecasting ml features --origin 2011-09-15
scripts/ml-python -m smartsupply.forecasting ml train --origin 2011-09-15 --model all --save-model
scripts/ml-python -m smartsupply.forecasting ml backtest
scripts/ml-python -m smartsupply.forecasting ml scores
scripts/ml-python -m smartsupply.forecasting ml inspect --product 23166
scripts/ml-python -m smartsupply.forecasting ml report
```

With a compatible local wheel cache, use the following offline setup inside a fresh activated environment.

```sh
python -m pip install --no-index --find-links=.venv-wheels-ml --only-binary=:all: -r requirements-dev.txt -r requirements-ml.txt
python -m pip install --no-index --no-build-isolation -e .
python -m pip check
```

### Intel macOS and OpenMP

On this Intel Mac the XGBoost wheel could not resolve `libomp.dylib`. [The launcher](../scripts/ml-python) verifies the copy supplied by the pinned Intel scikit-learn wheel, prepends its directory to the loader path **before starting Python**, and sets thread limits for that process. Activate the desired project environment first. No Homebrew, MacPorts, shell profile or system library changes are required. The equivalent manual check for an interactive shell follows.

```sh
source .venv/bin/activate
export DYLD_LIBRARY_PATH="$VIRTUAL_ENV/lib/python3.12/site-packages/sklearn/.dylibs${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
python -c 'import sklearn, xgboost; print(sklearn.__version__, xgboost.__version__)'
```

Prefer the launcher for repeated runs. The wheel's private directory can change on upgrade. Recheck after changing Python, platform or scikit-learn. The Linux workflow has no macOS loader configuration. Wheels and native libraries stay local.

### Architecture and artifacts

- [features.py](../src/smartsupply/forecasting/features.py) and [supervised.py](../src/smartsupply/forecasting/supervised.py) use Phase 4's shared calendar and weekly labels. Training tables remain in memory unless explicitly exported.
- [ml_models.py](../src/smartsupply/forecasting/ml_models.py) creates fresh estimators behind a common fit and prediction interface. [ml_backtesting.py](../src/smartsupply/forecasting/ml_backtesting.py) pairs outputs with the baseline cases, checks identical keys and reuses the scoring utilities. Reference counts, volumes and metrics must match before publishing a successful run.
- [ml_report.py](../src/smartsupply/forecasting/ml_report.py) records source and input hashes, versions, seed, parameters, training availability, fallback counts and timings. Local files live under `data/ml/`. The long prediction table includes the Phase 4 keys, predicted and actual units, prediction source and frozen segment labels. The standalone training command writes forecasts without accessing that week's labels.
- Select `Ridge`, `Forest`, `HistGB`, `XGBoost` or `all` for one origin. Only `--save-model` writes local Joblib files with hashes. Never load untrusted serialized objects. The CLI has no deserialization command.
- [ml_charts.py](../src/smartsupply/forecasting/ml_charts.py) produces the ten SVGs and aggregate JSON. Use `ml report --output data/ml/reproduced` to avoid changing tracked timings. Compare predictions from identical software and hardware first. A numerical tolerance of 1e-9 units applies to same-environment comparisons. Timings and their chart vary between runs. Cross-platform floating point and tree implementations may differ.

### Verification

A fresh CPython 3.12 environment installed from the local wheels passed all 86 offline tests, Ruff and pip check. Running the complete experiment again reproduced the prediction CSV, metrics JSON and nine non-timing SVGs byte for byte. The Phase 4 prediction CSV and metrics JSON also matched their original bytes. A separate calculation joined all 181,596 rows to the archived baseline panel and recomputed every pooled score within 1e-10 units or percentage points. The four standalone September 15 fits matched their backtest predictions exactly.

## Limitations and next decision

The eight autumn weeks share much of their training history. They cannot establish generalization across seasons, retailers or inventory conditions. A 1.23% reduction in MAE warrants further investigation, particularly where positive forecasts on quiet weeks carry a cost. Keep MA28, XGBoost and Ridge as distinct comparison points. Before any final evaluation, agree on error costs and selection criteria, test feature redundancy using earlier historical folds and freeze the procedure. The final four weeks remain sealed.
