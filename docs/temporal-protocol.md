# Temporal protocol · UCI daily-v2

Frozen before Phase 3 exploration. The business decision is how many units of gross recorded orders to expect for a product over the next replenishment cycle. Use a seven-calendar-day cycle as the primary planning assumption. It covers each weekday once and permits eight non-overlapping validation windows with a short history. Compare 14 and 28 days as secondary horizons for longer lead times. No lead time was measured.

| Partition | Inclusive local dates | Use |
| --- | --- | --- |
| Training | 2010-12-01 through 2011-09-15 | EDA, product analysis and initial fits in future phases |
| Validation | 2011-09-16 through 2011-11-10 | Eight weekly, four fortnightly or two four-week rolling windows |
| Final | 2011-11-11 through 2011-12-08 | Locked four weeks. One final evaluation of a frozen procedure |
| Boundary audit | 2011-12-09 | Exclude the last date as potentially truncated. Inspect timestamps and the previously flagged cancellation only |

For every future window, issue the forecast before the first day and use only earlier closed days available at that origin. The dataset has no ingestion time. Assume previous-day records have arrived, and later test reporting delays. Expand history only after outcomes arrive. Never tune on final results. Lock product eligibility, features, metrics, parameters and update rules before the first final origin. Evaluate weekly forecasts in sequence without changing the procedure. Use identical dates and eligibility across methods. Report coverage and cold starts separately.

Primary candidate label is the sum of daily-v2 gross units recorded over the next seven dates for a SKU in a verified reporting window. On a confirmed complete logging day, an absent product line contributes no booked units by definition. This does not identify demand or shelf availability. Flag windows with uncertain feed coverage and evaluate alternative assumptions separately. Do not silently score missing targets as zero. Preserve the sparse daily history.

Phase 2 inspected full-file integrity, aggregate counts and one known cancellation. This is a retrospective split, not a prospectively blind dataset. Only training data may determine Phase 3 rankings, distributions, policies or features. Keep the whole-file gap reconciliation and last-day forensic check separate. No random splits, future backfill, full-series normalization or selection on future product activity.

## Phase 4 pre-validation decisions

- Forecast one gross booked-unit total for the next seven dates after each Thursday close. Only the eight validation Fridays are permitted. At each origin include every previously observed product, with no recency, volume or lifespan filter. Report first appearances and their volume outside the forecast universe after issuance. Freeze Phase 3 segments on initial training. Assign subsequent entrants to a separate cohort.
- Regularize from each product's first record to the origin. On catalog-active days, a missing SKU contributes zero recorded units. Based on training Saturdays, assume Saturday is normally inactive. Count any actual Saturday bookings. For catalog-wide silence, use zero **recorded** units in the primary history and log all gaps. Sensitivity replaces unexpected historical gaps with the previous week's recorded value where available.
- Require at least one catalog record on each non-Saturday target date as a proxy for reporting. This cannot prove completeness. Still issue forecasts for all windows. If the proxy fails, flag the entire fold for every method, withhold its primary score and give the as-recorded comparison separately. Also report performance on absent SKU weeks versus weeks with observations. These retrospective slices never select a model's forecast population.
- Use last-day persistence, prior-week total (equivalent to a seven-day average), 14- and 28-day averages, expanding mean, simple exponential smoothing and Croston with and without SBA. Use fixed smoothing 0.1, with no parameter search. For short moving windows scale the available history to seven days. The calendar average is a fallback, not an assertion that pre-launch dates were available.
- Keep the gross history primary. Separately test the effect of removing only the known training reversal of 74,215 units after its cancellation, with cohorts, labels and origins unchanged. The excluded December event cannot influence the experiment.
- Compare absolute unit error, quadratic tail risk, signed error, consistency across origins and performance on sparse and short histories. WAPE and MAE have the same ordering on identical nonzero-volume panels. They are not independent votes. Retain more than one benchmark if the operational trade-offs warrant it.
