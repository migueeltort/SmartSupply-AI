# Weekly replenishment under uncertain bookings

## Planning decision

Every Thursday a planner chooses how many units of each known product to order. Ordering too little can leave requests unfilled while ordering too much ties up stock. The study compares five transparent rules under ten sets of assumptions.

**In the base simulation**, buffering MA28 served 219,929 more units than unbuffered MA28. It required 65.33 more units of average closing stock per product-week. Its modeled cost was 29,738.80 simulated currency units lower (2.79%). Higher holding charges or a longer lead reversed the cost ranking. These are retrospective scenario differences. The study establishes no realized financial savings.

![Simulated cost versus fill](inventory/tradeoff.svg)

## Data provenance and time boundary

D. Chen (2015), [Online Retail](https://doi.org/10.24432/C5BW33), UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [daily-v2 transformation](phase-2-audit.md) preserves accepted positive gross bookings. A booking can later reverse. Fulfilled quantities, lost demand and stock availability are unknown. Historical bookings are the exogenous request path for every simulation, including after a simulated stockout. The simulator never feeds its own fulfilled quantities back into the forecast.

The [Phase 6 decision](model-evaluation.md) retained MA28. This exercise uses the **already observed validation period** of 16 September through 10 November 2011. It is a retrospective policy comparison without an independent test. No policy fitting or search on outcomes was performed. The four final weeks from Phase 6 stay outside the replay. The existing loader checks the complete daily-v2 checksum and parses only the development prefix.

The [scenario design](inventory/protocol.json) was written and hashed before scoring. The CLI checks its SHA-256 against `9cec88f00ca3f6a11fdf6bf727a5f4881d460bed38429ddb6baae80b42196f97` and verifies the live configuration. The experiment is deterministic. A code revision plus this design and the pinned sales hash identify the inputs.

1. **Design** fixes the weekly event order, thresholds, costs, controls and parameter variations. No random draws are needed.
2. **Historical calibration** uses only each SKU's calendar prefix from first observation through that Thursday. The initial cutoff is 15 September. Rolling estimates can use earlier closed comparison weeks.
3. **Comparison** uses all eight consecutive origins through 3 November with the same path for each policy. An inactive known SKU stays eligible. A missing SKU line contributes zero recorded units. Unusual catalog silence on a non-Saturday invalidates a target week and stops the comparison. The check cannot detect partial outages.
4. **Description** breaks down the base case by 15 September ABC, frequency, variability and history. Later entrants stay separate. No subgroup results change ordering rules.

Each method covers 30,266 SKU-weeks and 1,188,551 recorded units. The 194 first appearances during target weeks accounted for 13,876 debut units outside eligibility. Those SKUs become eligible at the next review if one remains. No trimming, cancellation adjustment, future price, future stock or future product ranking is used.

## Data contract

The recommendation interface accepts a snapshot immediately after receipts. Distances in weeks use seven calendar days. Simulated currency units (SCU) have no exchange rate. The operational inputs below are assumptions, including the illustrative opening balance.

| Field | Type, units and constraint | Origin |
| --- | --- | --- |
| product_id | Nonempty string, previously observed at the origin | UCI SKU |
| observation_date | ISO local Thursday, one of eight approved closes | Review calendar |
| units_sold | Nonnegative integer gross units per product-date | UCI daily-v2 |
| forecast_units | Finite nonnegative real units for the following week | MA28 |
| forecast_horizon | Integer 7 days | Forecast protocol |
| inventory_on_hand | Integer units ≥ 0 after receipt | Simulated or supplied |
| inventory_on_order | Integer units ≥ 0 outstanding after receipt, zero for one-week lead in this schedule | Simulated or supplied |
| backorders | Integer units, fixed at zero for lost sales | Scenario |
| lead_time, review_period | Integer weeks, lead 1–3, review every week | Scenario |
| initial_weeks, pack | Nonnegative integer cover and positive integer order multiple | Scenario |
| service_level | Real in (0,1), requested buffer quantile | Scenario |
| holding_cost, shortage_cost | Positive finite SCU per closing unit-week and per lost unit | Scenario |
| ordering_cost, unit_purchase_cost | Nonnegative finite SCU per positive order and per ordered unit | Scenario |
| inventory_position | Integer units equal to on hand plus outstanding less backorders | Derived |
| lead_forecast, protection_forecast | Nonnegative estimated units over lead and lead plus review | Derived from MA28 |
| safety_stock | Nonnegative whole units for periodic protection | Derived |
| reorder_point | Whole-unit lead-time diagnostic under continuous review | Derived |
| order_up_to | Whole-unit target, null for fixed lots | Derived |
| recommended_order_quantity | Nonnegative integer units, multiple of pack | Derived |
| arrival_date | First day of receipt week, null for zero order | Derived |
| error_blocks, fallback, buffer_quantile | Closed sample size, boolean and probability or null without buffering | Derived |

A decision key is scenario, policy, product and origin. Missing stock is unknown and the CLI requires on-hand input. Omitted outstanding orders mean zero by explicit CLI convention. The simulator carries an ordered receipt queue. Standalone advice assumes existing lots follow the same fixed lead and arrive before the newly issued lot. There is no supplier capacity constraint.

## Mathematical basis

Let $F$ be seven times the mean of the last available 28 calendar days (or shorter known history), $L$ the deterministic lead in weeks and $R=1$ the interval between reviews. MA28 is a weekly forecast. Repeating the current value gives lead volume $LF$ and protection volume $(L+R)F$. The flat extension cannot anticipate a trend and never looks up forecasts from later origins.

- **Position** is $IP=H+O-B$ with on hand $H$, outstanding $O$ and backorders $B=0$.
- **Continuous review** would monitor position against $r=\lceil LF\rceil+SS_L$. We expose that lead-only reference for comparison. No periodic order uses it as a trigger.
- **Periodic review** sets $S=\lceil (L+R)F\rceil+SS_{L+R}$. For pack size $m$, order $m\lceil\max(0,S-IP)/m\rceil$ at every review. There is no negative order or return of excess stock.
- **EOQ** is an analytical reference, $Q^*=\sqrt{2DK/h_a}$, with annual units $D$, fixed order cost $K$ and annual holding cost per unit $h_a>0$. For 1,000 units/year, 10 SCU/order and 2 SCU/unit-year it gives 100 units. Its steady usage, instantaneous lot replenishment at receipt and no-shortage assumptions are weak for intermittent or changing bookings. It does not determine the weekly order.

### Empirical protection against uncertainty

For a block of $k$ weeks, compute a signed error $e_{u,k}=\sum_{j=1}^k y_{u+j}-kF_u$ from each prior Thursday $u$ with a known SKU and all $k$ target weeks closed and reporting by the current origin. A positive residual represents underforecasting. Each historical forecast uses the prefix ending at its own origin. Direct multiweek errors preserve the sequence within each block. Overlapping blocks are dependent. No square-root-of-time approximation, independence assumption, normal distribution or coverage guarantee is used.

Sort the $n$ errors and take the one-based order statistic at $\lceil(n+1)q\rceil$. Floor the result at zero and round upward to whole units. With fewer than 12 blocks or a rank above $n$, use the largest of zero, worst available positive block error and peak recorded weekly units, including a partial first week. The fallback keeps spikes and can be costly. Sparse histories can still produce zero buffers or unstable quantiles. The base Buffered policy used this fallback 2,313 times. A 95% setting increased that count to 4,402.

### Policies and optimization

| Policy | Weekly decision |
| --- | --- |
| Fixed | Repeat the opening 56-day weekly rate rounded up to a pack, including during inactivity. Short histories use the available span. |
| LastWeek | Use the previous seven days as the weekly rate in a periodic target without safety stock. Scale shorter histories to seven days. |
| MA28 | Periodic MA28 target without a buffer. |
| Buffered | MA28 with the empirical buffer at the scenario service quantile. |
| CostRatio | MA28 with the empirical buffer at $q=p/(p+h)$ using unit shortage cost and one week of holding cost. |

CostRatio borrows the single-period underage/overage trade-off. Fixed fees, multiple periods, a nonnegative buffer and outstanding orders limit that approximation. We score all costs separately. The finite comparison avoids fitting extra parameters to eight previously observed weeks. A policy is dominated if another has no higher cost and no lower unit fill with at least one strict improvement. The frontier ignores other objectives such as storage capacity.

## Simulation and accounting

Weekly transitions match the forecast frequency. Each product enters with initial cover times the weekly rate over up to 56 known days, rounded up, and no open orders. All policies share that state. There is no warm-up. Early shortages and terminal balances matter in an eight-week study.

1. At the boundary after Thursday close, receive all lots due before the next week's consumption. Review the post-receipt position.
2. Issue and charge for a positive order. A lot issued at review $t$ arrives at the opening of week $t+L$, after $L$ complete weeks of consumption. No immediate receipt is possible.
3. Fulfill the minimum of stock and proxy requests. Lose any excess once. No shortages enter a backlog.
4. Charge holding on closing balances. Carry outstanding lots forward in order. The last review follows the same rules as every other review. Report terminal stock and outstanding units separately, with no salvage, disposal or future holding credit.

The ledger checks initial plus receipts equals served plus terminal stock, orders equal receipts plus terminal pipeline, and requested equals served plus lost. Total simulated cost is $h\sum H_{close}+p\sum lost+K\,N_{orders}+c\sum Q$. Unit purchase cost $c$ is zero throughout the comparison because procurement prices are unavailable. This is a partial cost model. High ending stock and future commitments can make a short study optimistic.

**Unit fill** divides total served by total requested. **Cycle service** divides fully served receipt-to-receipt intervals by complete intervals. A positive receipt closes the preceding cycle before that week's requests and starts a new one. Initial and right-censored spans are excluded. Both ratios are null without their respective denominators. Cycle populations change with order frequency. A buffer quantile specifies the planning target. Realized service can differ.

A shortage week is a SKU-week with positive lost units. Consecutive shortages count separately. Zero closing balances include exact exhaustion and inactive items and provide only a weekly proxy for time without stock. Hourly or daily durations cannot be inferred. Mean stock is closing units divided by eligible SKU-weeks. Maximum stock is the largest individual post-receipt balance. Order count includes only positive lots.

## Results

[Complete aggregates and frontiers](inventory/results.json) include 50 policy-scenario combinations. All scenarios start from the same historical path. Base inputs are two weeks of opening cover, one-week lead, unit packs, 90% buffer quantile, 0.20 SCU holding, 2 SCU shortage and 5 SCU per order.

| Base policy | Fill | Cycle service (cycles) | Served | Lost | Shortage weeks | Mean stock | Orders | Total SCU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed | 64.72% | 76.40% (17,696) | 769,284 | 419,267 | 5,914 | 63.76 | 23,802 | 1,343,519.60 |
| LastWeek | 72.06% | 55.27% (4,243) | 856,470 | 332,081 | 4,909 | 70.55 | 7,904 | 1,130,717.80 |
| MA28 | 66.62% | 60.92% (7,802) | 791,860 | 396,691 | 6,360 | 34.74 | 12,087 | 1,064,089.00 |
| Buffered | 85.13% | 87.58% (9,933) | 1,011,789 | 176,762 | 2,268 | 100.06 | 15,024 | 1,034,350.20 |
| CostRatio | 86.15% | 88.07% (8,957) | 1,023,924 | 164,627 | 2,070 | 115.83 | 14,003 | 1,100,427.80 |

Buffered and CostRatio form the base frontier. The latter served 12,135 additional units for 66,077.60 additional SCU. Buffered finished with 451,083 units and 134,375 in transit versus 147,976 and 100,210 under MA28. A planner with limited storage might still prefer the unbuffered rule.

![Simulated cost breakdown](inventory/costs.svg)

[Total cost](inventory/total_cost.svg) · [Fill](inventory/fill_rate.svg) · [Shortages](inventory/shortage_weeks.svg) · [Mean stock](inventory/mean_stock.svg) · [Order count](inventory/orders.svg) · [Stock trajectory](inventory/inventory.svg) · [Issued and received](inventory/receipts.svg) · [Buffer and diagnostic point](inventory/safety.svg)

### One change at a time

| Variation from base | Buffered fill | Buffered mean stock | Buffered SCU | Lowest cost within scenario |
| --- | ---: | ---: | ---: | --- |
| Empty opening | 75.76% | 98.88 | 1,247,412 | MA28 |
| Four weeks opening | 86.64% | 115.84 | 1,088,412 | MA28 |
| Lead 2 weeks | 82.20% | 128.28 | 1,268,535 | MA28 |
| Lead 3 weeks | 72.60% | 129.86 | 1,505,473 | MA28 |
| Holding 0.50 | 85.13% | 100.06 | 1,942,910 | MA28 |
| Shortage 0.50 | 85.13% | 100.06 | 769,207 | MA28 |
| Fixed fee 25 | 85.13% | 100.06 | 1,334,830 | LastWeek |
| Service quantile 95% | 89.32% | 157.54 | 1,284,136 | MA28 |
| Packs of six | 85.37% | 101.96 | 1,033,073 | Buffered |

[Lead sensitivity](inventory/lead.svg) shows the unit-fill decline. At three weeks, Buffered's measured cycle service reaches 91.88% over only 6,122 complete cycles despite 72.60% unit fill. Large missed volumes, delayed first receipts and censoring make the service measures answer different questions.

### Segmentation

| Frozen cohort | Requested units | MA28 fill | Buffered fill | MA28 SCU | Buffered SCU |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 766,665 | 69.22% | 88.16% | 609,029 | 579,691 |
| B | 246,261 | 62.28% | 82.59% | 238,034 | 224,895 |
| C | 124,231 | 53.67% | 70.74% | 154,735 | 159,777 |
| Entrants | 51,394 | 80.03% | 86.80% | 62,292 | 69,987 |
| Frequent | 990,359 | 68.13% | 87.30% | 820,585 | 777,605 |
| Sparse | 146,151 | 51.77% | 69.89% | 179,285 | 183,876 |
| High variability | 961,731 | 66.25% | 85.46% | 837,909 | 811,955 |

[ABC comparison](inventory/abc.svg) uses initial volume cutoffs of 80% and 95%. Sparse means ADI above seven and high variability means positive-size CV² above one. Below two positive dates frequency and variation remain unknown. Cohorts across dimensions overlap. Buffering improved fill but raised cost for class C, sparse products and entrants. These are hypotheses for future tests with independent stock and fulfillment data. No segment hand-picking entered the simulation.

## Worked recommendation

At the 15 September close for 85123A, assume 1,090 units on hand and no open lots. MA28 gives 526.25 units. Protection volume is 1,052.50. Thirty closed two-week error blocks give a 2,152-unit buffer. The periodic target is 3,205 and the order is **2,115 units**, arriving 23 September. The separate continuous-review point is 2,513 units. Large empirical buffers warrant capacity review.

For a hand check, let lead equal two weeks, opening stock two and fixed weekly orders seven. Requests of 5, 1, 6, 9 and 0 produce receipts of 0, 0, 7, 7 and 7. Closing stock is 0, 0, 1, 0 and 7. Five units are lost and 14 remain in transit. At base cost rates, 1.60 holding plus 10 shortage plus 25 ordering equals 36.60 SCU. Unit fill is 16/21 and one of two completed cycles is fully served.

## Local reproduction

Use the repository root. The [standard setup](../README.md#getting-started) supports Python 3.12. Inventory adds no dependency. On Intel macOS with the existing local wheel cache, the following setup keeps a relocatable CPython 3.12.16 distribution in ignored `.venv-python/` and an independent environment in `.venv-inventory/`. On first use it needs either uv with network access or `STANDALONE_ROOT` pointing to a trusted local python-build-standalone root. Set `UV_BIN` if uv is outside PATH. Subsequent installs use local wheels. The original environment is untouched. The launcher scopes OpenMP to its child process.

```sh
scripts/setup-inventory
source .venv-inventory/bin/activate
python -m smartsupply.inventory protocol
python -m smartsupply.inventory scenarios
python -m smartsupply.inventory simulate
python -m smartsupply.inventory compare
python -m smartsupply.inventory results --scenario lead2
python -m smartsupply.inventory recommend --product 85123A --origin 2011-09-15 --on-hand 1090
python -m smartsupply.inventory report
python -m smartsupply.inventory charts
scripts/ml-python -m pytest -q
```

Use `scripts/setup-inventory --clean` for a separate offline wheel installation and full checks. Each clean run leaves a new ignored verification environment. A fresh clone without local wheels should use the standard project setup. Follow the [data guide](data-pipeline.md) to prepare daily-v2. Protocol, scenarios and charts require no dataset. Simulation writes the paired base ledger and all aggregate scores under ignored `data/inventory/`. Repetition checks existing evidence before writing. Reports verify local checksums and reject a mismatch with published results. Charts redraw the twelve SVGs from the public JSON alone.

A local repeat took 22.18 seconds wall time including startup. The 151,330 base ledger rows matched the original validation MA28 forecasts and labels. The ledger SHA-256 was `da71e39729dc2ee27b9f1fdf6bd224a31023d133373663216a62d83a791769c9`. Timing depends on hardware and concurrent activity.

The [implementation](../src/smartsupply/inventory/) separates the forecasting adapter, policy mathematics, receipt ledger, experiment coordinator and presentation. The [tests](../tests/test_inventory.py) use offline fixtures. No production orders, database writes or cloud calls occur.
