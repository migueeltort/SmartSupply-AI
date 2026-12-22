# Changelog

## Unreleased

- Recorded the local Phase 12A rehearsal and pinned the Terraform provider lock for read-only initialization. The release gate also checks PostgreSQL host authentication.

- Prepared an Ireland EC2 design, Terraform mock checks, a synthetic-only TLS overlay and a recovery plan. No AWS resources provisioned.
- Updated setup-node independently to v6.4.0 for the action runtime. Dashboard Node stays at 22.

## Phase 11 · PR #10

- Completed Alpine verification, including both datasets and recovery. See [scan coverage](docs/image-review.md).

- Recorded the blocked Debian demo scan and prepared isolated Alpine candidates for PostgreSQL 16 and Python 3.12. Updated Mako, Nginx package floors and image reporting. Refresh scans at each release.

- Recorded Phase 10 approval at PR #9.
- Added local Compose services, role separation, synthetic and historical import modes, SPA proxy and recovery instructions.
- Added container browser, availability, SBOM, scan and image restoration gates.

- Recorded Phase 9 approval and merge in PR #8.
- Split dashboard routes, deferred hidden sales rows and added bundle and contrast gates.
- Added advice cancellation, response checks, API headers, grouped sales totals and local benchmark tooling.

- Recorded Phase 8 approval and merge in PR #7.
- Added a local React dashboard for catalog, sales, forecast studies, inventory scenarios and weekly recommendations.
- Extended two existing GET resources with optional sales buckets and retrospective weekly outcomes. Added component and browser test definitions.

- Recorded Phase 7 approval and merge in PR #6. Preserved the frozen MA28 decision and simulation evidence.
- Added a PostgreSQL schema, Alembic migration, audited release importer, disposable Docker runner and isolated integration checks.
- Added local FastAPI v1 queries, stateless weekly advice, OpenAPI documentation and synthetic HTTP tests.

- Recorded Phase 6 approval and the merge of PR #5. MA28 remains the seven-day reference.
- Added retrospective weekly lost-sales simulation, dated replenishment advice, empirical protection buffers, pack rounding and cost versus service comparisons.
- Added ten simulated inventory scenarios, aggregate evidence, twelve SVGs, offline tests and a project-local Python 3.12.16 setup for Intel Macs.

- Closed Phase 5 after PR #4 and documented the Phase 6A evaluation design.
- Recorded 46 development fits and froze the Hybrid procedure before the final four weeks. Added guarded evaluation, exact replay and integrity checks.
- Added the final model card, aggregate scores and 13 reproducible charts. Retained MA28 after Hybrid increased final MAE by 1.83% despite a 3.50% validation reduction.

- Added 20 origin-bounded features and CPU training for Ridge, Random Forest, histogram gradient boosting and XGBoost. Recorded validation errors, paired differences, fallback counts, feature diagnostics and ten SVG charts.
- Added the forecasting ML subcommands, optional local model exports, the Intel Mac OpenMP launcher, pinned ML dependencies and Linux CPU workflow installation.
- Added offline regression tests for label availability, future-data changes, paired evaluation, reproducibility and local persistence.

- Recorded Phase 4 approval and the merge of PR #3. Retained MA28 and Seasonal as paired validation references for Phase 5.

- Recorded Phase 3 approval and specified the seven-day validation protocol.
- Added eight distinct baseline forecasts, expanding-window evaluation, product inspection, paired metrics and sensitivity checks for missing records and a training reversal.
- Added local reproduction instructions, validation aggregates and eight SVG comparisons. Added offline tests for eligibility, temporal isolation, known answers and repeatability.

- Recorded Phase 2 approval and the chronological protocol for Phase 3.
- Added a daily-v2 analysis command, training-only segmentation, eleven SVG figures, a notebook and a separate integrity audit.
- Added offline tests for temporal isolation, aggregation, segmentation and repeatable output.

- Fixed false price rejections in numeric Excel cells, added field-level trimming counts and bounded XML records. Regenerate daily-v2 outputs before use.

- Added local CSV, XLSX and ZIP import, an explicit UCI download command and SHA-256 snapshot manifests.
- Added daily product sales processing, optional product scope, quarantine indexes and JSON quality reports.
- Added offline pipeline and CLI tests, source comparison, data contract and reproduction instructions.

- Added Python package metadata, help and version commands with isolated smoke tests.
- Defined pinned development dependencies, Ruff rules and a GitHub Actions workflow.
- Documented architecture decisions, contribution and security policies and the 13-phase roadmap.
