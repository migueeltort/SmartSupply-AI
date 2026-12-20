# SmartSupply AI

An end-to-end machine learning platform for demand forecasting and intelligent inventory optimization.

**Status · Phase 1 — Project Foundation (in progress)**

The installable Python package currently exposes help and version information. The repository includes smoke tests, a CI workflow definition and a development plan. Data ingestion, forecasting, replenishment, the API, the dashboard and deployment are all future work.

[Architecture](docs/architecture.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Problem and objectives

A planner needs to decide when to order and how much to buy before the next delivery. Sales are an imperfect signal of demand. An empty shelf can produce zero sales even when customers want to buy. A forecast also needs context such as lead time, stock on hand and open orders.

The goal is to make the reasoning behind an order traceable, from the sales records available on a given date to forecast errors and inventory outcomes.

## Planned features

| Question | Planned capability |
| --- | --- |
| What happened? | Import and validate sales histories. Explore trends, seasonality and gaps by product. |
| What might sell next? | Generate product forecasts and compare simple baselines and learned models at the same historical cutoffs. |
| What should we order? | Estimate stockout risk and propose order dates and quantities under explicit lead-time and stock assumptions. |
| How well does it work? | Track forecast errors and inventory KPIs. Expose forecasts through a REST API and a browser dashboard. |

## Architecture and technology

A modular monolith will keep business logic in one Python package. A future API and batch commands will call the same use cases. The frontend will consume the API. See the [design decisions](docs/architecture.md) for boundaries and trade-offs.

| Stage | Tools |
| --- | --- |
| Foundation | Python 3.12, venv, pip, setuptools, type annotations, Pytest, Ruff configuration and GitHub Actions workflow |
| Data and modeling (planned) | Pandas, NumPy, scikit-learn and XGBoost. PyTorch requires evidence of added value. |
| Product (planned) | PostgreSQL, SQLAlchemy, FastAPI, React and TypeScript |
| Delivery (planned) | Docker, Compose, CI/CD and a cost-reviewed AWS deployment |

## Project structure

| Path | Purpose |
| --- | --- |
| `src/smartsupply/` | Installable Python package and command entry point |
| `tests/` | Installed-package smoke tests |
| `.github/workflows/` | Python check workflow |
| `docs/` | Architecture and technical decisions |
| `data/`, `notebooks/`, `scripts/` | Local data policy, exploration rules and automation conventions |
| `frontend/`, `infrastructure/` | Design notes for later phases |

Domain modules will appear with their first tested behavior. The [roadmap](ROADMAP.md) lists their dependencies.

## Getting started

Use Git and CPython 3.12 with pip. Open the repository root in a POSIX shell. The commands below assume access to PyPI or a populated package cache. No database, environment variables, credentials or cloud account are required.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
python -m pip check
python -m smartsupply --version
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. The development requirements include the pinned build backend and test dependencies from `requirements-test.txt`. For a test-only environment substitute that file in the install command. Ruff requires the full development installation.

## Testing

Run these checks at the repository root with the virtual environment active.

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

Tests launch the installed package in an isolated interpreter from a temporary directory. They check version metadata, default help and invalid arguments. The [CI definition](.github/workflows/ci.yml) runs the checks on pull requests targeting main and pushes to main. It has no deployment step.

## Development roadmap

1. **Phases 1–3** — Establish the project, qualify a dataset and explore demand patterns.
2. **Phases 4–6** — Backtest baselines, train candidates and evaluate out of time.
3. **Phases 7–9** — Simulate inventory policies and expose results through the database, API and dashboard.
4. **Phases 10–13** — Harden, package, deploy with approval and publish reproducible evidence.

See [all 13 phases and acceptance criteria](ROADMAP.md). No performance claims are available yet.

## Author

Miguel Tort Soler · Third-year Data Science and Artificial Intelligence student at UDIT, Spain.

## License

[MIT](LICENSE) © 2026 Miguel Tort Soler. Third-party datasets retain their own terms.
