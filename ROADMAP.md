# SmartSupply AI development roadmap

Phase 1 is complete. [Verified foundation workflow](https://github.com/migueeltort/SmartSupply-AI/actions/runs/50641343315). Phase 2 closed with [PR #1](https://github.com/migueeltort/SmartSupply-AI/pull/1) at `bc803dd`. See the [full audit](docs/phase-2-audit.md). Phase 3 closed with [PR #2](https://github.com/migueeltort/SmartSupply-AI/pull/2) at `e71786b`. Phase 4 closed with [PR #3](https://github.com/migueeltort/SmartSupply-AI/pull/3) at `646545d`. Phase 5 closed with [PR #4](https://github.com/migueeltort/SmartSupply-AI/pull/4) at `5d7d3ba`. Phase 6 closed with [PR #5](https://github.com/migueeltort/SmartSupply-AI/pull/5) at `81f7b14`. The [evaluation plan](docs/model-evaluation-plan.md) and [final study](docs/model-evaluation.md) document the decision to retain MA28. Phase 7 closed with [PR #6](https://github.com/migueeltort/SmartSupply-AI/pull/6) at `7f0ed33`. Phase 8 closed with [PR #7](https://github.com/migueeltort/SmartSupply-AI/pull/7) at `91b84fd`. Phase 9 closed with [PR #8](https://github.com/migueeltort/SmartSupply-AI/pull/8) at `d6bca74`. Phase 10 closed with [PR #9](https://github.com/migueeltort/SmartSupply-AI/pull/9) at `5dd4173`. Phase 11 closed with [PR #10](https://github.com/migueeltort/SmartSupply-AI/pull/10) at `237d06a`. Phase 12A passed the local rehearsal and awaits release checks and PR review. Phase 12B requires separate authorization. Record evidence for every acceptance criterion before closing a phase. Obtain the author's approval before advancing.

## Phase 1: Project Foundation

- **Objective** — Establish a reviewable, reproducible Python project.
- **Tasks** — Check the environment and owner, initialize main, define module boundaries, pin dependencies, configure CI, inspect staged files and publish safely.
- **Deliverables** — Installable package, smoke tests, workflow, contribution and security policies, architecture, MIT license and roadmap.
- **Dependencies** — Python 3.12, Git, package access and verified GitHub credentials.
- **Acceptance** — A clean installation prints the package version. Pytest, Ruff lint and format checks pass. The public repository has the intended owner and description. Its main commit matches the reviewed commit and has a successful CI run.

## Phase 2: Data Acquisition and Data Engineering

- **Objective** — Create a lawful, repeatable sales history with a defined observation grain.
- **Tasks** — Compare public sources for license, coverage and stockout information. Specify identifiers, units, time zone, returns, duplicate rules and missing dates. Validate schema and quarantine invalid rows. Separate raw and derived data.
- **Deliverables** — Source and license record, data dictionary, ingestion command, validation summary and synthetic fixtures.
- **Dependencies** — Accepted Phase 1 and approved dataset terms.
- **Acceptance** — Two imports of the same snapshot produce identical sorted records and counts. Tests reconcile accepted and rejected rows, detect duplicates and distinguish missing observations from zero sales. No private data enters Git.

## Phase 3: Exploratory Data Analysis

- **Objective** — Identify demand patterns and data limitations before modeling.
- **Tasks** — Fix the forecast horizon, evaluation dates and final holdout before exploring training data. Profile gaps, returns, sparsity, stockouts, trends and seasonality by product.
- **Deliverables** — Reproducible analysis, charts with units and an evaluation protocol.
- **Dependencies** — Phase 2 dataset, dictionary and validation report.
- **Acceptance** — A fresh run regenerates figures and reconciles totals to the training slice. Document the treatment of censored demand and demonstrate that holdout dates were excluded.

## Phase 4: Baseline Forecasting

- **Objective** — Establish reference errors for the approved seven-day horizon.
- **Tasks** — Implement last-value, seasonal naive and trailing-mean forecasts. Use rolling-origin backtesting with training strictly before each evaluation window. Define short-history fallback and missing-target rules.
- **Deliverables** — Baseline implementations, fold manifest, dated predictions and metric tests.
- **Dependencies** — Phase 3 horizon, seasonal periods and split protocol.
- **Acceptance** — Hand-calculated examples match MAE (mean absolute error), RMSE (root mean squared error) and WAPE (sum of absolute errors divided by sum of absolute actuals, expressed as a percentage). Report WAPE as undefined for zero denominator and include counts. Tests prove training labels were available at each origin and all models score the same eligible rows.
- **Evidence** — [Validation report](docs/baseline-forecasting.md), [folds and metrics](docs/baselines/metrics.json) and [offline tests](tests/test_forecasting.py). The approved comparison covers eight validation weeks and 1,188,551 recorded units across 30,266 eligible product-weeks per model. MA28 and Seasonal are the Phase 5 references.

## Phase 5: Machine Learning Forecasting

- **Objective** — Test whether learned relationships improve on simple forecasts.
- **Tasks** — Build lagged, shifted rolling and known calendar features. Fit preprocessing separately within each training fold. Compare a scikit-learn candidate and XGBoost. Keep unknown future observations out of multi-step forecasts. Log seeds, parameters, dataset hash, revision and dependency versions.
- **Deliverables** — Training and prediction commands, feature definitions, experiment manifests and validation predictions.
- **Dependencies** — Phase 4 baselines and shared backtesting harness.
- **Acceptance** — Changing future observations cannot change earlier features or forecasts. Repeated runs reproduce results within a stated tolerance. Candidates and baselines cover identical folds. Any PyTorch trial requires a documented hypothesis and compute budget.
- **Evidence** — [Study](docs/machine-learning-forecasting.md), [paired metrics](docs/ml/metrics.json), [timing manifest](docs/ml/timing.json) and [offline model tests](tests/test_ml.py). All six methods use the same eight folds. PR #4 passed CI and was approved and merged.

## Phase 6: Model Evaluation and Improvement

- **Objective** — Select a defensible model using out-of-time evidence.
- **Tasks** — Predeclare selection metric and tie-breakers. Tune only on historical folds. Compare MAE, RMSE, WAPE, runtime, bias and errors by product and horizon. Freeze selection before opening the final holdout.
- **Deliverables** — Reproducible comparison table, residual analysis, final holdout report and model card.
- **Dependencies** — Phase 5 candidates and Phase 4 reference results.
- **Acceptance** — Recompute metrics from saved predictions. Document every exclusion and one final chronological evaluation. Keep the baseline if added complexity fails the stated decision rule. Retain PyTorch only with measured benefit.

The [frozen policy](docs/evaluation/frozen.json) met three of six final conditions across four weeks. The study retains the baseline. The owner approved the decision after PR #5 passed CI.

## Phase 7: Inventory Optimization

- **Objective** — Connect forecasts to replenishment dates, quantities and stockout risk.
- **Tasks** — Define lead-time demand, safety stock, open orders, pack sizes and service targets. Compare a reorder policy with a fixed reference policy in a chronological simulator.
- **Deliverables** — Policy module, scenario assumptions, dated recommendations and simulator report.
- **Dependencies** — Phase 6 forecasts and documented observed or simulated inventory inputs.
- **Acceptance** — Hand-worked cases cover delayed receipts, zero demand and low stock. Orders are nonnegative and respect pack sizes. Inventory balances reconcile. Compare fill rate, stockouts and average stock on identical scenarios.

[Phase 7 evidence](docs/inventory-optimization.md) covers five weekly policies and ten retrospective scenarios. PR #6 was approved and merged with 121 tests passing. The simulated costs and service levels depend on assumed inventory inputs.

## Phase 8: Database and REST API

- **Objective** — Persist runs and serve auditable results.
- **Tasks** — Design PostgreSQL keys, constraints, indexes and migrations. Implement SQLAlchemy persistence and a batch import CLI and FastAPI endpoints for forecasts, replenishment and KPIs. Define access boundaries, validation, errors and pagination.
- **Deliverables** — Schema diagram, migrations, API and OpenAPI examples.
- **Dependencies** — Phase 2 data contract and Phases 6–7 output contracts.
- **Acceptance** — Migrations build a clean database. Integration tests verify idempotent imports, rollback on failure, access restrictions, invalid requests, missing products and retrieval of a known run.

[Database design](docs/database.md) and [REST contracts](docs/api.md) describe the implementation. The approved release imported 1,054,057 rows and exposed 14 REST paths.

## Phase 9: Frontend and Analytics Dashboard

- **Objective** — Let a planner inspect demand and review recommendations.
- **Tasks** — Build typed React views, product and date filters, forecast comparisons, stock alerts and KPI definitions. Cover loading, empty, stale and error states.
- **Deliverables** — Dashboard, API client, component tests and demonstration scenario.
- **Dependencies** — Phase 8 API and example responses.
- **Acceptance** — A browser test selects a product and verifies dates, units, values and alerts against the API. Keyboard navigation and error recovery work in the documented scenario.

The [dashboard guide](docs/dashboard.md) describes the six views, API additions and checks. PR #8 merged on Ubuntu 24.04.

## Phase 10: Testing, Security and Performance

- **Objective** — Assess end-to-end reliability and resource use.
- **Tasks** — Review trust boundaries, dependencies and authorization. Add regression, abuse-case and load tests. Define workload, environment, latency and memory budgets before measurement.
- **Deliverables** — Threat model, regression suite and benchmark report with reproduction commands.
- **Dependencies** — Integrated system through Phase 9.
- **Acceptance** — The documented workload meets the stated budgets. Unauthorized access tests pass. Resolve critical findings and record remaining risks with owners before release.

See the [quality report](docs/quality.md). The owner confirmed 191 checks and clean Python and npm audits at merge.

## Phase 11: Docker and CI/CD

- **Objective** — Package the verified system and extend the initial CI checks into release automation.
- **Tasks** — Build non-root images, configure Compose health checks and migrations, test clean startup, scan artifacts and define release and rollback gates.
- **Deliverables** — Dockerfiles, Compose configuration, CI/CD workflows and release runbook.
- **Dependencies** — Phase 10 quality gates and a working Docker engine.
- **Acceptance** — A fresh checkout starts the stack with documented commands. Smoke tests reach UI and API. Failed checks block releases. An identified image can be restored in a rehearsal.

See the [local container runbook](docs/containers.md). The owner confirmed both CI jobs. See the [206 local test executions and scan limits](docs/image-review.md).

## Phase 12: AWS Deployment

[Phase 12A](docs/aws.md) covers local design, guardrails and rehearsal only. Phase 12B is pending budget and deployment approval.

- **Objective** — Demonstrate a controlled cloud deployment.
- **Tasks** — Estimate costs, obtain explicit approval before resource creation, define least-privilege roles, configure secrets, alerts, logs and rollback. Deploy and tear down an approved environment.
- **Deliverables** — Architecture and cost record, infrastructure definition, operations guide and sanitized deployment evidence.
- **Dependencies** — Phase 11 artifacts, approved AWS scope and spending limit.
- **Acceptance** — Verify access controls, health, a sample request, logs and rollback. Inventory resources after teardown and document any retained resources and charges.

## Phase 13: Portfolio and Final Documentation

- **Objective** — Make the work independently reviewable.
- **Tasks** — Update setup instructions, diagrams, decisions, limitations, model results, demo and release notes. Audit public artifacts for sensitive information and licensing.
- **Deliverables** — Portfolio README, reproducible case study, demonstration and tagged release.
- **Dependencies** — Evidence from all previous phases.
- **Acceptance** — A reviewer can reproduce the example from a clean checkout, trace each metric to its run and verify the release checks. Identify simulated inputs and disclose limitations.
