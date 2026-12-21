# SmartSupply AI local API v1

The REST API reads one PostgreSQL release and computes weekly advice on request. The service is anonymous and intended only for local research. The OpenAPI schema at `/openapi.json` describes request types, examples, validation responses and output fields. Swagger UI is at `/docs`.

## Walkthrough

Install the [Python dependencies and Docker prerequisites](database.md#local-setup). From the repository root in an activated environment, run the following command.

```sh
scripts/postgres-local demo
```

This creates an isolated database, migrates it, imports two explicitly synthetic products twice and starts Uvicorn. Open [Swagger UI](http://127.0.0.1:8000/docs). The default UI needs access to its CDN assets. The JSON schema and curl requests work locally without a browser. In a second terminal try the following requests.

```sh
host=http://127.0.0.1:8000
api="$host/api/v1"
curl -fsS "$host/health"
curl -fsS "$host/ready"
curl -fsS "$host/openapi.json"
curl -fsS "$api/products?limit=1"
curl -fsS "$api/products/10001"
curl -fsS "$api/products/10001/sales?start=2011-09-10&end=2011-09-11"
curl -fsS "$api/analytics/sales"
curl -fsS "$api/products/10001/forecasts?model=MA28&study=example"
curl -fsS "$api/models"
curl -fsS "$api/models/runs"
curl -fsS "$api/models/evaluations?model=MA28"
curl -fsS "$api/inventory/scenarios"
curl -fsS "$api/inventory/simulations?scenario=base&policy=Buffered"
curl -fsS "$api/inventory/simulations/base-Buffered"
curl -fsS "$api/inventory/recommendations" -H 'Content-Type: application/json' \
  -d '{"product_id":"10001","observation_date":"2011-09-15","inventory_on_hand":3,"policy":"Buffered","pack":4}'
```

The illustrative response below shows selected fields for the synthetic product. One unit per day gives a seven-unit MA28 forecast. Two weeks of protection require 14 units. After three units on hand the shortfall is 11, rounded up to three packs of four.

```json
{
  "snapshot": "demo",
  "model": "MA28",
  "forecast_units": 7.0,
  "inventory_position": 3,
  "safety_stock": 0,
  "order_up_to": 14,
  "recommended_order_quantity": 12,
  "arrival_date": "2011-09-23",
  "simulated": true,
  "purchase_order": false
}
```

Stop the demo with Ctrl+C. To use the historical evidence instead, run `scripts/postgres-local check` and then `scripts/postgres-local uci-v2` with the [required local inputs](database.md#audited-import). Try SKU `85123A`, study `baselines` and an illustrative on-hand count of 1,090 at the same close with pack size one. Compare with the existing CLI.

```sh
python -m smartsupply.inventory recommend --product 85123A --origin 2011-09-15 --on-hand 1090
```

## Resource contracts and dashboard

The table maps dashboard views to existing reads under `/api/v1`. The client can generate types from OpenAPI. Keep dates as calendar strings, preserve identifier case and show the snapshot, study, units and simulated status. The [React client](dashboard.md) scopes cached reads to the active snapshot.

| View | GET resource | Inputs and interpretation |
| --- | --- | --- |
| Overview | `/analytics/sales` | Inclusive start, end and optional product_id. Units are null when there are no observations. |
| Catalog | `/products`, `/products/{product_id}` | Filter list by abc A, B, C or entrant. A missing class means unclassified. |
| History | `/products/{product_id}/sales` | Inclusive start and end. Observed gross units only. Nullable GBP price serializes as a decimal string. |
| Forecast history | `/products/{product_id}/forecasts` | Filter by model, study, start and end of **issue dates**. Each forecast includes its seven target dates as start and end. |
| Comparison | `/models`, `/models/runs`, `/models/evaluations` | Available models and MA28 reference, batch provenance and scores. Filter scores by model and study. Keep validation and final periods separate. |
| Simulation comparison | `/inventory/scenarios`, `/inventory/simulations`, `/inventory/simulations/{simulation_id}` | Filter runs by scenario and policy. Costs use simulated currency, fill and service are fractions. |

Health checks live outside the versioned prefix. `GET /health` tests process liveness. `GET /ready` also requires a database connection, revision 0001 and the configured snapshot. The application factory reads settings once. Restart to switch snapshots.

Lists return `snapshot`, `items`, `offset`, `limit` and `has_more`. The bounded model vocabulary is a single object. Pages default to 50 rows (10 for runs), maximum 100. Advance offset by limit up to 1,000,000. Ordering follows the primary key within a release, with dates first for histories. Known resources with no matches return empty pages. The calendar spans 2010-12-01 through 2011-12-09. Date filters default to the last complete day, 2011-12-08. Explicit inclusion of the last partial date is flagged. UCI studies are baselines, ml, evaluation and final. No results are refit or reselected.

### Optional dashboard fields

- `GET /api/v1/analytics/sales?bucket=weekly` includes a series of start, end, recorded units and observed_days. Use `daily` for one-day buckets. Weeks start on the requested start date. Empty intervals are omitted. Date bounds apply before grouping. Omit bucket to retain the original total-only response.
- `GET /api/v1/products/85123A/forecasts?study=final&include_actual=true` adds actual_units over each stored seven-day target period. A week with no bookings for an eligible SKU contributes zero recorded units, consistent with the historical evaluation convention. This retrospective label is excluded by default. It is never passed to the planner.
- Simulation metrics include order count, received units and shortage product-weeks where available. Receipt timestamps are outside this aggregate contract.

## Stateless replenishment

`POST /api/v1/inventory/recommendations` accepts a JSON object. The server calls the same [policy functions](inventory-optimization.md) as the CLI. Keep rounding, lead-time extension and uncertainty estimation on the server.

| Input | Unit or allowed values |
| --- | --- |
| product_id, observation_date | Known SKU at one of eight Thursday closes from 2011-09-15 through 2011-11-03 inclusive, ISO YYYY-MM-DD |
| inventory_on_hand, inventory_on_order | Whole units 0–100,000,000 after receipts. On-hand is required. Pending defaults to zero and must be zero at one-week lead. |
| policy | Fixed, LastWeek, MA28, Buffered (default), CostRatio |
| forecast_horizon, review_period, lead_time | Seven days, one week, one to three whole weeks respectively |
| service_level, pack | Fraction strictly between zero and one (default 0.90), whole pack of 1–10,000 units |
| holding_cost, shortage_cost | Simulated currency per unit-week and per lost unit, each 0.000001–1,000,000 |
| ordering_cost, unit_purchase_cost | Simulated currency per order and per unit, each 0–1,000,000 |

Only sales and catalog activity on or before the close reach the signal builder. Historical ABC, realized prices, future cancellations and later stock are excluded. The shared calendar records missing days after first observation as zero gross bookings. A missing record cannot establish zero latent demand. MA28 extends flat across protection weeks. Fixed and LastWeek have their own weekly basis. Buffered and CostRatio use completed historical error blocks and report the fallback flag when evidence is sparse. The reorder point is diagnostic. The expected arrival assumes an order placed after the close and a whole-week lead from the next day. No order is placed or stored.

## Failure and access boundaries

Errors carry `code`, a safe `message` and `request_id`. Match this identifier to the response header `X-Request-ID`. Handle missing resources (404), invalid dates or quantities (422), unavailable storage (503) and internal errors (500) separately. Requests with unknown body fields fail validation. Body size is capped at 8,192 bytes, path at 256 characters and query at 2,048 bytes (413 or 414). Local host checks reject other hosts (400). Cross-origin access is denied (403) unless a single explicit local HTTP origin is configured with `SS_ORIGIN`.

Structured logs contain method, route template, response status, elapsed milliseconds, request ID and a server-error flag. Avoid access logs that include raw query strings. The browser origin check provides no user identity. Keep Uvicorn on 127.0.0.1. Before external access, require authenticated users, authorization by role and dataset, TLS, managed secrets, rate limits, audited access, dependency review and a tested backup and recovery plan. Do not expose private artifacts through a public demo.
