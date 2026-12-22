# Architecture decisions

## One application, explicit boundaries

The CLI now calls the [data pipeline](data-pipeline.md) directly. Snapshot storage, input readers and daily aggregation live under `src/smartsupply/data/`. SQLite is temporary local working storage. PostgreSQL holds application evidence. The local browser client consumes the same release through HTTP. Arrows show calls or data flow. Each Python box belongs to the same application and release.

```mermaid
flowchart LR
    Web[React dashboard] -. JSON .-> HTTP[FastAPI v1]
    HTTP --> Storage[SQLAlchemy repository]
    HTTP --> Stock[Inventory policies]
    Stock --> Forecast[Forecasting and MA28]
    Batch[Batch commands] --> Cases[Offline studies and imports]
    Cases --> Data[Data validation and preparation]
    Cases --> Forecast
    Cases --> Stock
    Cases --> Storage
    Storage --> DB[(PostgreSQL)]
```

Keep a single composition point for wiring dependencies. Batch jobs can run separately from request handling with the same package and environment. Serve persisted forecast runs by default so reads do not trigger retraining. Consider a service split only after measuring an independent scaling or reliability requirement.

## Module ownership as features arrive

| Under `src/smartsupply/` | Responsibility | Boundary |
| --- | --- | --- |
| `data/` | Parse, validate and normalize inputs | Preserve source identity, event time and availability time. Never silently fill unknown sales with zero. |
| `forecasting/` | Share feature logic between fitting and prediction. Own evaluation and temporal folds. | Accept explicit cutoffs, horizons and versioned inputs. Return forecasts independently of HTTP or SQL. |
| `inventory/` | Translate dated demand forecasts and inventory position into decisions | Take forecasts as values. Know nothing about model classes. |
| `database/` | SQLAlchemy mappings, transactions and queries | Keep ORM objects inside the adapter. Enforce uniqueness and referential integrity in PostgreSQL. |
| `api/` | Validate requests and serialize results | Call application use cases. Keep HTTP errors out of the domain. |

The Python package is the backend. A second top-level backend tree would duplicate ownership and complicate imports. Create a module when it has behavior to test. No empty packages, service broker, feature store or orchestration platform are needed today.

## Decision trace and evaluation

A future run should identify its dataset fingerprint, code revision, environment, seed, parameters, forecast origin, horizon and product keys. Track the location dimension only if the source supports it. Record units and time zone. Store observations and predictions separately so actuals can arrive later without overwriting forecasts.

At each origin, restrict input to records actually available then. Fit transforms inside the training fold. Only known future covariates may cross the origin. Reserve a final time window for one evaluation of the selected approach. Compare models on matching products, dates and horizons. Include error slices and the behavior of intermittent series.

Inventory decisions also require stock on hand, pending deliveries, lead times and a service objective. If unavailable, label scenario assumptions and simulate them separately from observed sales. Evaluate lost units and holding exposure alongside forecast error. A lower error alone does not establish a better ordering policy.

## Technology choices

- **Python 3.12, pip and setuptools** give one installable package with pinned development dependencies. A single supported Python minor keeps local and CI checks comparable. Ruff enforces annotation presence. It does not prove type correctness.
- **Pandas and NumPy** suit an initial in-memory dataset. Measure memory use before adopting distributed processing. Start with naive forecasts, then scikit-learn and XGBoost for tabular lag features. Consider PyTorch only if time-based validation shows a useful gain relative to compute, latency and maintenance.
- **PostgreSQL and SQLAlchemy** support versioned study evidence and analytical queries. Use FastAPI for typed HTTP contracts and OpenAPI. React with TypeScript consumes those contracts through a loopback proxy.
- **GitHub Actions** starts with read-only checks. Compose coordinates the API, web server, storage and two one-shot jobs. Choose AWS services only after specifying load, budget, identity boundaries and teardown. No resources are provisioned by this design.

## Inventory replay

The weekly simulator lives in `inventory/`. The signals adapter consumes a closed calendar prefix and a forecasting callable. A policy receives a dated signal's numeric values and the current position. It cannot query the source file. Each scenario, policy and product has a separate receipt queue. The coordinator attaches the weekly booking proxy and aggregates outcomes. The CLI exposes the same recommendation function independently of replay.

Weekly transitions match the forecast granularity and avoid simulated intraday precision. The trade-off is that zero closing balances only approximate time out of stock. The lost-sales ledger keeps the historical booking signal exogenous so all policies face the same path. JSON aggregates and SVGs remain separate from local SKU-level traces. See the [contract and assumptions](inventory-optimization.md).

## Storage and request boundaries

The [importer](database.md) runs outside HTTP and loads a verified release in a single transaction. Products and forecasts use snapshot-scoped keys. Study metrics and scenario parameters are shared by all corresponding rows. The [local API](api.md) injects a query interface per request. A closed sales prefix feeds the existing MA28 signal and weekly policy functions. Pydantic maps request fields and filters response fields. The browser uses versioned JSON contracts.

This separation keeps the expensive work out of interactive requests. A synchronous connection pool bounds database concurrency. The synthetic release supports walkthroughs without redistributing individual historical rows. The current API is local and anonymous. A public deployment requires separate security and operational work.

## Dashboard boundary

Six client routes share one typed HTTP module. React Router keeps the selected SKU in the URL. TanStack Query separates server data by snapshot, resource, filters and page. Local component state holds unsaved inputs. The client avoids downloading entire catalogs or individual forecast panels. It fetches aggregate study collections in bounded pages and fails visibly if the safety limit is exceeded.

The database groups recorded units by day in a single query. FastAPI optionally groups them into seven-day display intervals and attaches realized units to a page of stored forecasts using one additional bounded read. The advice endpoint never receives those outcomes. Existing model selection, simulation and recommendation code stays independent of the view layer. See [the client guide](dashboard.md).

## Quality boundaries

React lazy routes share one chart chunk. An error boundary isolates rendering
and import failures from navigation. TanStack Query keeps the one-minute
snapshot cache, propagates abort signals and avoids automatic retries.
Readiness and release metadata refresh every 30 seconds to detect a switch.
The planner owns its mutation controller and validates echoed inputs before
displaying advice. Static headers protect JSON separately from Swagger UI.
Sales summaries aggregate per SKU before computing catalog counts.
See the [quality report](quality.md) for budgets and pending database checks.

## Local container topology

```mermaid
flowchart LR
    Browser -->|loopback 8080| Web[Nginx and React]
    Web -->|internal HTTP| API[FastAPI as ss_reader]
    API -->|SELECT| DB[(PostgreSQL 16)]
    Volume[(Persistent volume)] --- DB
    DB -->|healthy| M[Alembic as ss_owner]
    M -->|completed| I[Importer as ss_import]
    I -->|append only| DB
    I -->|completed| API
    API -->|ready| Web
```

The API and both jobs share one image and the existing Python modules.
The proxy preserves the external host for same-origin checks. Only the
database network resolves db. The settings allow this exact service name
alongside loopback. Startup waits for database availability, migration,
validated import and readiness in order. See the [runbook](containers.md).

## Proposed cloud boundary

[Phase 12A](aws.md) retains the modular monolith and local-only defaults.
An optional TLS proxy admits synthetic data requests to the existing web
gateway. PostgreSQL and FastAPI stay off public ports. The [operator
runbook](aws-operations.md) separates image publication, host provisioning
and public access. None has been executed in AWS.
