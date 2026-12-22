# SmartSupply AI

SmartSupply AI uses UCI Online Retail transactions to investigate a planning question. How many gross units will customers order for each known product over the next seven days?

**[Phase 12A · AWS design, not deployed](docs/aws.md) · [Container runbook](docs/containers.md) · [Quality and performance](docs/quality.md) · [Interactive dashboard](docs/dashboard.md)**

Trace gross bookings from a case-sensitive SKU lookup to a weekly forecast and a simulated replenishment recommendation. The React workspace also compares forecast studies and the cost and service trade-offs of five inventory policies.

## Local container demo

With a local Docker engine, Compose and OpenSSL, run the following from the repository root.

```sh
scripts/stack-init && docker compose up --build -d
```

Open [the dashboard](http://127.0.0.1:8080) once /ready returns 200. This demo uses synthetic products. Stop it with `docker compose stop`. Review the [runbook](docs/containers.md) for private historical inputs and recovery. The stack is local and unauthenticated.

**Phase 8 · [Local REST API](docs/api.md) · [PostgreSQL design](docs/database.md)**

The backend connects a versioned sales snapshot to stored forecast runs and simulated inventory decisions. A planner can inspect a weekly forecast and request a pack-rounded recommendation using an explicit stock position. The local demo uses synthetic products. No order is placed.

**Phase 7 · [Inventory simulation and replenishment](docs/inventory-optimization.md)**

How much stock should a planner hold when the next delivery is a week away? The CLI compares five weekly policies in ten simulated scenarios. Across 30,266 historical product-weeks, adding an empirical buffer to MA28 raised simulated unit fill from 66.62% to 85.13% in the base scenario. Mean closing stock rose from 34.74 to 100.06 units. Longer delivery times changed the cost ranking.

![Cost versus service in the simulated base scenario](docs/inventory/tradeoff.svg)

The inventory study replays previously observed validation dates. Actual stock, lead times and costs are unavailable. These are scenario results without evidence of realized business savings.

**Forecast reference · [Phase 6 final evaluation](docs/model-evaluation.md)**

The Python CLI checks and aggregates invoice lines, builds product histories at each Thursday close and compares weekly forecasts. Each expanding fit sees only labels that have closed by that date. The [frozen protocol](docs/evaluation/frozen.json) fixed the model, routing rules and acceptance criteria before the four final weeks.

A hybrid of a 28-day moving average (MA28) and XGBoost reduced validation MAE by **3.50%** across 30,266 product-weeks. On 15,590 subsequent cases it increased error by **1.83%**. MA28 remains the reference at **27.27 units MAE**. Ridge had the lowest final RMSE. The comparison also includes Seasonal Naive and standalone XGBoost.

![Weekly forecast errors across two periods](docs/evaluation/mae.svg)

Only four late-year weeks informed the final comparison. Gross bookings can include later reversals. Stock availability and lost demand are unknown. This local research project has an unauthenticated API. A local dashboard is under verification.

[Workbook audit](docs/phase-2-audit.md) · [Exploration](docs/exploratory-data-analysis.md) · [Notebook](notebooks/03_exploratory_data_analysis.ipynb) · [Baselines](docs/baseline-forecasting.md) · [Supervised models](docs/machine-learning-forecasting.md)

[Dataset comparison](docs/datasets.md) · [Data contract](docs/data-contract.md) · [Pipeline guide](docs/data-pipeline.md)

[Architecture](docs/architecture.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Problem and objectives

A planner needs to decide when to order and how much to buy before the next delivery. Sales are an imperfect signal of demand. An empty shelf can produce zero sales even when customers want to buy. A forecast also needs context such as lead time, stock on hand and open orders.

The goal is to make the reasoning behind an order traceable, from the sales records available on a given date to forecast errors and inventory outcomes.

## Planned features

| Question | Planned capability |
| --- | --- |
| What happened? | Extend the offline analysis with interactive filtering. |
| What might sell next? | Assess performance over more seasons with independent data. |
| What should we order? | Extend the simulator to measured stock positions and supplier constraints. |
| How well does it work? | Track forecast errors and inventory KPIs. Validate the dashboard with a broader set of independent data. |

## Architecture and technology

A modular monolith keeps business logic in one Python package. The API and batch commands share forecasting and inventory functions. The frontend consumes the API over HTTP. See the [design decisions](docs/architecture.md) for boundaries and trade-offs.

| Stage | Tools |
| --- | --- |
| Foundation | Python 3.12, venv, pip, setuptools, type annotations, Pytest, Ruff configuration and GitHub Actions workflow |
| Data pipeline | Python CSV and XML readers, temporary SQLite storage, SHA-256 snapshots and JSON reports |
| Exploration and weekly baselines | Python standard library, deterministic CSV and JSON reports, SVG charts |
| Machine learning | NumPy, pandas, scikit-learn, XGBoost on CPU and optional local Joblib exports |
| Local backend | PostgreSQL 16, SQLAlchemy 2, Alembic, Psycopg 3, FastAPI, Pydantic, Uvicorn, HTTPX |
| Local client | React, TypeScript, Vite, React Router, TanStack Query and Recharts |
| Delivery | Docker Compose, GitHub Actions and a proposed Terraform deployment |

## Project structure

| Path | Purpose |
| --- | --- |
| `src/smartsupply/` | Installable Python package and command entry point |
| `tests/` | Offline package, data, temporal isolation, model and HTTP tests |
| `migrations/`, `integration/` | PostgreSQL schema history and integration checks |
| `.github/workflows/` | Python check workflow |
| `docs/` | Architecture and technical decisions |
| `data/`, `notebooks/`, `scripts/` | Local data policy, exploration rules and automation conventions |
| `frontend/` | Local analytical client, component tests and browser checks |
| `infrastructure/` | Design notes for later phases |

Ingestion lives in `src/smartsupply/data/`, descriptive analysis in `src/smartsupply/eda/` and weekly backtesting in `src/smartsupply/forecasting/`. The [roadmap](ROADMAP.md) lists their dependencies.

## Getting started

Use Git and CPython 3.12 with pip. Open the repository root in a POSIX shell. The commands below assume access to PyPI or a populated package cache. The default tests and offline CLI need no database or cloud account.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements-dev.txt -r requirements-ml.txt -r requirements-api.txt -r requirements-http.txt
python -m pip install --no-build-isolation -e .
python -m pip check
python -m smartsupply --version
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. The development requirements include the pinned build backend and test dependencies from `requirements-test.txt`. The full test suite also needs the ML requirements. The ingestion and baseline commands can run without the ML libraries.

## Prepare sales data

From a connected terminal, request the public [UCI Online Retail](docs/datasets.md) archive. The full archive was processed locally. The command below requires network access.

```sh
snapshot=$(python -m smartsupply import --download)
python -m smartsupply validate "$snapshot"
python -m smartsupply process "$snapshot"
python -m smartsupply report "$snapshot"
```

For a local file, follow the [download and reproduction guide](docs/data-pipeline.md) or test offline with Pytest. Raw records may contain customer identifiers. Never commit data files.

## Explore observed sales

The [Phase 3 report](docs/exploratory-data-analysis.md) covers 3,620,617 gross units in the training window. The top 805 products account for 80.02% of volume. A 74,215-unit order with a matching cancellation illustrates why gross bookings and realized sales can diverge.

![Concentration by unit volume](docs/eda/abc.svg)

With the [audited ZIP and daily-v2 files](docs/phase-2-audit.md) present, regenerate the training aggregates, calendar tables and figures from the repository root.

```sh
python -m smartsupply.eda
```

The notebook can also run from the checked-in aggregates without the raw data. The [temporal protocol](docs/temporal-protocol.md) reserved the last four eligible weeks for final evaluation.

## Validate weekly forecasts

With the audited daily-v2 sales file present, compare eight methods on the same eligible products over eight expanding windows.

```sh
python -m smartsupply.forecasting backtest
python -m smartsupply.forecasting scores
python -m smartsupply.forecasting report
```

The [validation report](docs/baseline-forecasting.md) recommends a 28-day moving average as a reference. It scored 27.97 units MAE and 71.23% WAPE across 30,266 product-weeks. The target is gross recorded orders.

![Weekly baseline errors](docs/baselines/errors.svg)

## Compare supervised forecasts

[Read the validation study](docs/machine-learning-forecasting.md) or inspect the [paired metrics](docs/ml/metrics.json). XGBoost reduced MAE by 1.23% versus MA28. MA28 was closer in 21,383 cases, and Ridge had the lowest RMSE. Phase 5 used validation dates only.

![Weekly errors on identical product panels](docs/ml/errors.svg)

On Intel macOS, use the repository launcher to supply the scikit-learn wheel's OpenMP runtime to XGBoost. It only changes the child process. See the [offline setup and commands](docs/machine-learning-forecasting.md#reproduce-locally). On Linux or Windows, use `python` in place of `scripts/ml-python`.

```sh
scripts/ml-python -m smartsupply.forecasting ml backtest
scripts/ml-python -m smartsupply.forecasting ml scores
scripts/ml-python -m smartsupply.forecasting ml inspect --product 23166
scripts/ml-python -m smartsupply.forecasting ml report --output data/ml/reproduced
```

## Inspect the frozen evaluation

Rebuild all 13 charts from public aggregate evidence and inspect the protocol without accessing transaction data or training any models.

```sh
python -m smartsupply.forecasting.final_charts
scripts/ml-python -m smartsupply.forecasting.final protocol
```

See the [final model card and reproduction guide](docs/model-evaluation.md) for the comparison, coverage, error analysis, safeguards and replay requirements.

## Simulate weekly replenishment

Use the repository root and an installed package. The protocol and charts work from checked-in aggregates. Simulation and recommendations require the audited daily-v2 file. On an Intel Mac with the local wheels, see the [durable Python setup](docs/inventory-optimization.md#local-reproduction).

```sh
python -m smartsupply.inventory protocol
python -m smartsupply.inventory scenarios
python -m smartsupply.inventory simulate
python -m smartsupply.inventory compare
python -m smartsupply.inventory results --scenario lead2
python -m smartsupply.inventory recommend --product 85123A --origin 2011-09-15 --on-hand 1090
python -m smartsupply.inventory report
python -m smartsupply.inventory charts
```

[Policy assumptions](docs/inventory/protocol.json) · [Simulated results](docs/inventory/results.json) · [Methods and limitations](docs/inventory-optimization.md)

## Try the local backend

With the environment above and a local Docker Engine, run the following commands separately. The second keeps the demo database and HTTP process alive until Ctrl+C.

```sh
scripts/postgres-local test
scripts/postgres-local demo
```

Open [Swagger UI](http://127.0.0.1:8000/docs) and follow the [curl walkthrough](docs/api.md#walkthrough). See [storage and import](docs/database.md) for private historical artifacts. No full dataset download is required for the synthetic demo.

## Explore the dashboard

With the backend running, use [the dashboard setup](docs/dashboard.md#run-locally) to install frontend dependencies and start Vite on loopback. Select a product, explore daily and weekly bookings, review the final MA28 comparison and inspect simulated ordering policies. The planner uses the same server-side calculation as the CLI. The synthetic and historical releases are explicitly labeled.

## Testing

Run these checks at the repository root with the virtual environment active.

```sh
python -m ruff check .
python -m ruff format --check .
scripts/ml-python -m pytest -q
```

Tests launch the installed package in an isolated interpreter from a temporary directory. They cover the original CLI, ingestion, malformed sources, chronology, duplicate handling, zero sales, missing observations, checksums, supervised model fits, shared panels and repeat runs. CI uses synthetic fixtures and requires no dataset download. The [CI definition](.github/workflows/ci.yml) runs the checks on pull requests targeting main and pushes to main. It has no deployment step.

## Development roadmap

1. **Phases 1–3** — Establish the project, qualify a dataset and explore demand patterns.
2. **Phases 4–6** — Backtest baselines, train candidates and evaluate out of time.
3. **Phases 7–9** — Simulate inventory policies and expose results through the database, API and dashboard.
4. **Phases 10–13** — Harden, package, deploy with approval and publish reproducible evidence.

See [all 13 phases and acceptance criteria](ROADMAP.md). Phase 8 closed with PR #7. Phase 9 closed with PR #8. Phase 10 closed with PR #9. Phase 11 closed with PR #10. Phase 12A passed a local synthetic TLS rehearsal. Release checks and CI are pending. Deployment requires separate approval. Further model selection needs a new evaluation period.

## Author

Miguel Tort Soler · Third-year Data Science and Artificial Intelligence student at UDIT, Spain.

## License

[MIT](LICENSE) © 2026 Miguel Tort Soler. Third-party datasets retain their own terms.
