# PostgreSQL study store

The local backend connects one immutable release to observed gross bookings, forecasts, study scores and hypothetical stock decisions. It does not collect customers or process orders. [API guide](api.md) · [Sales contract](data-contract.md) · [Inventory assumptions](inventory-optimization.md)

## Local setup

Use CPython 3.12 and a local Docker Engine on Linux or Docker Desktop on Intel macOS. Run commands from the repository root. The [standard setup](../README.md#getting-started) installs the pinned Python dependencies into a virtual environment. For an existing Intel Mac inventory environment use the following commands. The first step needs access to a package index. Keep both wheel directories private.

```sh
source .venv-inventory/bin/activate
scripts/setup-api download
scripts/setup-api install
scripts/setup-api clean
```

The installer uses only the project wheel directories after download. The clean check builds another environment, installs development, ML, API and HTTP test dependencies and runs the default suite. Keep the existing ML cache. Download a complete wheel set for each target platform. Wheels compiled for macOS cannot be reused on Linux. See [Intel Mac setup](inventory-optimization.md#local-reproduction) for the existing Python runtime and OpenMP launcher.

Runtime requirements are split into HTTP and validation (`requirements-web.txt`), PostgreSQL, migrations and settings (`requirements-api.txt`, which includes web), and test client (`requirements-http.txt`). The ingestion and forecasting CLI still runs without web dependencies. SQLAlchemy 2 and Psycopg 3 use synchronous sessions for short reads and batched offline writes. Alembic records schema history. FastAPI dispatches synchronous routes to worker threads. No async driver or background job service is required.

## Disposable databases

```sh
docker version
python -m alembic heads
python -m alembic upgrade head --sql
python -m pytest -q integration/test_contract.py
scripts/postgres-local test
scripts/postgres-local demo
```

The SQL preview and contract tests need no server. Only a live PostgreSQL test can verify migrations and constraints. The shell runner uses a fresh `postgres:16-bookworm` container for each invocation, with an ephemeral loopback port and random credentials. The first run may download an image. The tag follows PostgreSQL 16 maintenance updates. No host database or existing volume is attached. Exiting stops only this container and removes its anonymous storage. Keep the demo running while using [Swagger and curl](api.md#walkthrough).

| Mode | Work performed on a fresh instance |
| --- | --- |
| `test` | Check an empty schema, upgrade, downgrade, upgrade again, test rollback, constraints, immutability, read access, filters, HTTP, cutoff isolation and a query plan. Uses fixtures only. |
| `demo` | Migrate, import a synthetic release twice, then serve on loopback with a SELECT-only login. |
| `check` | Migrate, import local UCI evidence twice, reconcile counts, run two query plans and check API results against known study values. Requires private local artifacts. |
| `uci-v2` | Migrate, import the reviewed UCI release twice, then serve locally with a SELECT-only login. |

CI runs the default suite and the disposable test mode. Never point integration tests at an existing database. Revision `0001` creates tables in foreign-key order from the versioned SQLAlchemy mappings in `schema_v1.py`. Keep that file stable for future migrations. Downgrade requires an online emptiness check and refuses populated tables. Restrict downgrade to disposable test instances.

## Entity relationships

```mermaid
erDiagram
    SNAPSHOTS ||--o{ PRODUCTS : catalogs
    PRODUCTS ||--o{ DAILY_SALES : records
    SNAPSHOTS ||--o{ FORECAST_RUNS : identifies
    FORECAST_RUNS ||--o{ MODEL_EVALUATIONS : scores
    MODEL_EVALUATIONS ||--o{ FORECASTS : summarizes
    PRODUCTS ||--o{ FORECASTS : receives
    SNAPSHOTS ||--o{ INVENTORY_SCENARIOS : defines
    INVENTORY_SCENARIOS ||--o{ SIMULATIONS : compares
    MODEL_EVALUATIONS ||--o{ SIMULATIONS : references
    SIMULATIONS ||--o{ INVENTORY_REVIEWS : traces
    PRODUCTS ||--o{ INVENTORY_REVIEWS : concerns
```

Every primary key starts with `snapshot`. Every child references that snapshot. Composite foreign keys keep related products, runs and simulations within the same release. The diagram omits redundant direct snapshot arrows.

| Table | Remaining key | Meaning and constraints |
| --- | --- | --- |
| snapshots | — | Unique SHA-256 manifest fingerprint, source, sales hash, JSONB source hashes and import timestamp with timezone |
| products | product_id | Case-sensitive code, first observed date, nullable historical ABC or entrant cohort |
| daily_sales | product_id, day | Nonnegative gross units (bigint), nullable price in GBP per unit (numeric 22,12) |
| forecast_runs | study | Batch config, horizon fixed to seven days, prediction hash, nullable revision and execution timestamp |
| model_evaluations | study, model | Positive case count, volume, finite MAE, RMSE and signed bias in units, WAPE in percent or null at zero volume |
| forecasts | study, model, product_id, origin | Finite nonnegative weekly units. Derive dates from the origin and horizon. |
| inventory_scenarios | scenario | Protocol hash and JSONB policy inputs including lead time of one to three weeks |
| simulations | simulation_id | Unique scenario and policy pair per snapshot, reference forecast, duration, frontier membership and JSONB results with nonnegative simulated cost |
| inventory_reviews | simulation_id, product_id, origin | Simulated position after receipts, open units, safety stock, order suggestion and fallback flag |

Run configuration is shared across origins. Study and model distinguish repeated references such as MA28 across phases. Scores and simulation outcomes have one owner each. Scenario parameters and auxiliary metrics stay together in JSONB because they are retrieved as a unit and evolve with the protocol. Search keys, dates and quantities remain relational. The review table keeps the position and suggested quantity from the same historical decision together. Ad hoc advice is stateless.

## Audited import

```sh
python -m smartsupply.database audit demo
python -m smartsupply.database audit uci-v2
scripts/postgres-local check
# To explore that same release on another fresh local instance
scripts/postgres-local uci-v2
```

The audit reads files without a database. The importer accepts either a deterministic two-product synthetic example or the complete reviewed release. For UCI it needs the original local daily-v2 sales file under the processed snapshot, the predictions CSVs in `data/{baselines,ml,evaluation,final}/` and `data/inventory/ledger.csv`. The loader checks SHA-256 against the versioned reports, frozen selection and inventory design. It does not train models or repeat the simulation. See [source and license](datasets.md). Do not publish private row exports, binary models or the transaction workbook.

| Release | Products | Daily rows | Runs | Scores | Forecasts | Scenarios | Simulations | Reviews |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Synthetic demo | 2 | 294 | 1 | 1 | 2 | 1 | 1 | 2 |
| Audited UCI inputs | 3,919 | 275,982 | 4 | 23 | 622,738 | 10 | 50 | 151,330 |

These are input counts. The full database check independently requires matching counts on import and replay. The ledger contains detail only for the base scenario. Other scenarios have aggregate results. The historical ABC cohort is fixed at 15 September 2011. Later validation arrivals are entrants. Products absent from the validation panel have null ABC. No cohort is used to calculate advice. Execution time is null where source artifacts omit it. Revision identifies the available study or freeze reference. Import time records the database transaction separately.

Each load takes a transaction-scoped advisory lock and inserts batches of up to 1,000 rows. File checks, chronology, eligibility, model counts, database keys and checks guard the release. A failure rejects the batch as a whole and rolls back all inserts. The CLI reports one rejected batch when the number of bad rows is unknown. An identical manifest returns counts under `unchanged`. A changed fingerprint under an existing identifier fails. There are no updates. Row triggers block updates and deletes. A new approved release needs a new key and reviewed hashes. Restrict owner privileges, including TRUNCATE, to administration.

## Configuration and query costs

The Docker runner supplies settings in its own environment. For a separately provisioned **empty local development database** use [.env.example](../.env.example) with private environment variables. Host must be loopback, database name starts with `smartsupply_`, and the password must be nonempty. Use a migration owner for the first two commands below, then a separate read-only login for the API. Confirm the target database before running migrations.

```sh
python -m alembic upgrade head
python -m smartsupply.database import demo
# In a shell configured with the read-only login and SS_SNAPSHOT=demo
python -m uvicorn smartsupply.api.app:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Select `SS_SNAPSHOT=uci-v2` and the matching import argument for the historical release. The API opens one read-only transaction per database request. Sessions close on errors and the engine is disposed on shutdown. Four pooled connections and two overflow slots are available per process. Default pool and connection timeout is five seconds. Statement timeout defaults to 15 seconds and the runner uses 30 seconds.

Primary keys cover product sales and exact lookups. Secondary indexes cover ABC browsing, date-range aggregation and SKU forecast history. Pages read at most one extra row. Analytics uses SQL aggregates. Advice retrieves one product prefix and the distinct active dates across the catalog to detect recording gaps. Catalog aggregation, deep offsets and the active-date scan merit profiling on larger snapshots. The local check prints EXPLAIN ANALYZE with buffers for sales and forecast history, then measures 20 sequential warm ASGI recommendations including SQL but excluding browser and TCP overhead. Compare plans on the intended dataset before adding indexes or caches.
