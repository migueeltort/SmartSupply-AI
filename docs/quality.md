# Phase 10 quality gates

## Workload and budgets set before the comparison

Use an in-process HTTPX ASGI client with four concurrent GETs, eight warm-ups
and 200 measured calls per path. Run on a local Intel Mac. Track median and
nearest-rank p95/p99 in milliseconds, CPU seconds and process peak RSS.
Require zero failed or inconsistent responses. Target p95 below 50 ms for
fixture HTTP handling and below 500 ms for the isolated UCI database run.
Target Python process peak below 512 MiB excluding the database and imports.
These are local engineering goals, not service guarantees. Treat p99 as
descriptive (two observations above it). Target entry JS below 100 kB gzip
and each minified chunk below 500 kB. Report total JS separately.

## Local evidence

Base `d6bca74` includes PR #8. The owner reported 173 checks at merge.
The baseline rerun here passed 148 Python and 10 component tests, pip check,
Ruff, lint, type checking and build. Docker permission denied prevented
PostgreSQL and both browser runs. The modified tree passed 152 Python and
21 Vitest tests. These totals exclude all integration and browser tests.

Intel Mac, Darwin 24.4.0, Python 3.12.16, Node 22.24.0, Vite 7.3.1.
One production build per comparison, decimal kB. Sizes exclude CSS and HTML.

| JS | Minified | gzip |
|---|---:|---:|
| Previous single file | 714.47 | 204.06 |
| Shared entry | 229.46 | 75.40 |
| Shared charts | 462.89 | 122.42 |
| Catalog and product module | 3.96 | 1.53 |
| Planner | 7.75 | 3.12 |
| Overview | 4.91 | 2.13 |
| Analytics | 4.58 | 2.05 |
| Inventory | 4.98 | 1.87 |
| All new chunks combined | 718.53 | 208.50 |

A cold catalog route needs about 76.93 kB gzip and the overview about
199.95 kB, estimated from chunk dependencies. Loading every route costs
about 4.44 kB gzip more than before. Lazy loading helps most for direct
product and planner visits. Charts remain the largest dependency. Extra
request waterfalls can offset savings on mobile. No device timing was
available. The sales disclosure now creates at most one row per displayed
period only on expansion, reusing cached values without a network request.

The following measurements cover validation, middleware, routing, serialization
and HTTPX overhead. The fixed reader returns empty pages and one sales point.
The initial reference request and warm-ups are excluded from percentiles.
CPU includes warm-up. RSS is the process high-water mark. One run per version
cannot distinguish small effects from scheduler variation.

| GET | Before median / p95 / p99 ms | After median / p95 / p99 ms |
|---|---:|---:|
| /ready | 3.27 / 3.95 / 4.24 | 3.35 / 4.24 / 4.83 |
| /api/v1/models | 3.29 / 4.33 / 4.58 | 3.34 / 4.20 / 4.82 |
| /api/v1/products?limit=12 | 4.08 / 5.49 / 5.96 | 3.78 / 4.60 / 5.13 |
| /api/v1/analytics/sales?bucket=weekly | 3.99 / 5.06 / 5.74 | 3.99 / 4.92 / 5.26 |
| /api/v1/inventory/simulations?limit=50 | 3.91 / 4.87 / 5.20 | 3.86 / 4.76 / 5.00 |

All 1,000 timed responses per run matched their path reference. CPU was
1.425 then 1.403 seconds and peak RSS was 45.51 then 45.55 MiB. This meets
the fixture budget. Network, PostgreSQL and physical device latency remain unknown.

## Sales and database review

Daily sales have a snapshot/product/date key and a snapshot/date/product
index. The summary now counts per-product groups and sums their counts
and units. PostgreSQL can use hash aggregation instead of sorting every
product occurrence for COUNT DISTINCT. The date grouping remains a separate
bounded query. Empty inputs preserve zero observations, zero products and
null units. No extra index, cache or migration was added without plan evidence.
Offset pagination is bounded at 100 rows and offset 1,000,000. Deep offsets
can still incur linear work. Consider keyset pagination if measured workloads justify it.

The offline release audit validated 1,054,057 records across nine resources,
including 622,738 forecasts and 151,330 inventory reviews. Release fingerprint
`05e4f31ad8eb009a3cb728ad4d20ce22f29c5e7dc27b16c0efecc730c9d95aeb`.
This audit checks source artifacts without importing into PostgreSQL.

An independent Python check on the verified daily-v2 CSV compared direct
and grouped totals through Dec 8 and Dec 9 for the catalog, one SKU and
an absent key. All six matched. Dec 8 included 274,902 observations, 3,918
products and 5,535,360 units. Including the partial day gave 275,982,
3,919 and 5,629,298. This checks arithmetic only. Run the SQL equivalence
tests, full release assertions and paired EXPLAIN ANALYZE before accepting
the query change. Review actual rows, sort spills, buffers and execution
time across repeated warm runs. Reconsider the query if it regresses.
The PostgreSQL run uses the same ASGI client with real database I/O.

## Trust boundaries and outstanding risk

- Treat browser input as untrusted. Vite binds to loopback with CORS disabled.
  The API restricts Host and Origin, rejects ambiguous values, limits request
  bodies to 8 KiB and bounds queries, dates and identifiers. SQLAlchemy
  binds values and routes select allowed resources. Reviewers should keep
  raw SQL limited to constant statements and bound parameters.
- Anonymous local processes can read data. Host and Origin checks do not
  authenticate users. Before exposure the backend owner must add identity,
  authorization, rate and concurrency controls, TLS, request deadlines,
  restricted documentation and secret management. The temporary server
  separates a SELECT-only web role from the migration owner and runs read-only
  transactions. Verify actual grants on every future deployment.
- React escapes text. Error tests exercise markup as text, malformed pages,
  outages and retries. The HTTP boundary suppresses SQL and stack details,
  sends no-store, nosniff, frame denial and no-referrer, and denies active
  content on API paths. See [MDN on nosniff](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options).
  A production HTML content policy and a full nested payload validator
  remain frontend work. Never embed secrets in Vite environment variables.
- Workflow permissions remain contents read with pinned actions and checkout
  credentials disabled. A limited Git history pattern scan found no matches
  for private key headers, AKIA IDs or common GitHub token prefixes.
  This cannot rule out every secret. The maintainer owns pre-release scanning.
- All 43 applicable Python requirements matched installed versions. npm ls
  passed and all 354 lock entries had registry URLs and integrity fields.
  DNS blocked npm audit and pip-audit was unavailable. Advisory status is
  unresolved. Resolve critical findings before release. Deprecation metadata
  flags ESLint 9.39.2, Recharts 2.15.4 and transitive whatwg-encoding 3.1.1.
  Keep pins for this comparison. The frontend owner should trial the
  [ESLint upgrade](https://eslint.org/version-support/) with compatible
  plugins and the [Recharts migration](https://github.com/recharts/recharts/wiki/3.0-migration-guide)
  separately with keyboard, tooltip, responsive and size checks. Update the
  encoding library through its parent. Avoid automatic forced upgrades.

## Accessibility and resilience

Each route has a named-controls and main-focus test using jsdom. Overview
offers tabular metrics and service counts, catalog uses labeled paging and
lookup, sales exposes interval rows, forecasts show weekly outcomes, inventory
includes sensitivity tables and the planner announces advice in a polite
live region. Editing inputs aborts the pending recommendation and discards
stale output. A response must echo the submitted values and simulation flags.
Navigation contains view failures and offers reload. Existing reduced-motion
styles disable the loading spinner and chart animation stays disabled.

Relative luminance checks on card backgrounds measured 15.19 for text,
7.50 for muted text, 10.32 for mint and 9.47 for the focus ring. Default
control borders improved from 1.74 to 4.65. Mobile planner fields use 16px
text. The frontend owner must check all populated states, zoom, browser focus
order, VoiceOver and small-screen layouts. No accessibility certification is implied.

## Reproduce

Follow the [dashboard prerequisites](dashboard.md) and activate the local
environment. Keep ports 8000 and 5173 free. Use only disposable local Docker
containers. The check and bench modes require private UCI artifacts.

```sh
source .venv-inventory/bin/activate
python -m pip check
python -m ruff check .
python -m ruff format --check .
scripts/ml-python -m pytest -q
python scripts/benchmark.py
python -m smartsupply.database audit uci-v2
scripts/postgres-local test
scripts/postgres-local check
scripts/postgres-local bench
cd frontend
npm ci --no-fund --no-audit
npm ls --all
npm run lint && npm test && npm run build && node quality.mjs
npx --no-install playwright install chromium
SS_E2E=demo npm run e2e
SS_E2E=uci-v2 npm run e2e
npm audit
```

With a separately installed pip-audit and network access, run from the root
`pip-audit --no-deps --disable-pip -r requirements-dev.txt -r requirements-ml.txt -r requirements-api.txt -r requirements-http.txt`.
For a baseline comparison use a separate checkout at d6bca74 with its own
installed environment and copy only the fixture benchmark script there.
The local quality checks require no training or changes to experiment files.

## Security refresh after the first local gates

The owner reached the audit step after PostgreSQL and browser verification.
The local passing Playwright marker and 28 captures cover both releases and
viewports. New SQL timings were not retained. The dependency gates blocked
publication. All timings and build sizes above predate the following changes.

- API runtime uses [pydantic-settings 2.14.2](https://github.com/advisories/GHSA-4xgf-cpjx-pc3j).
  Alembic uses [Mako 1.3.12](https://github.com/advisories/GHSA-2h4p-vjrc-8xpq),
  which also includes [the 1.3.11 fix](https://github.com/advisories/GHSA-v92g-xgxw-vvmm).
- Browser runtime moves react-router-dom and [react-router to 7.18.5](https://github.com/advisories/GHSA-qhgm-jj2j-75wj)
  within major 7. The SPA does not use a router server.
- Development uses [Vite 7.3.8](https://github.com/advisories/GHSA-p4f5-76q4-ffq7)
  with [esbuild 0.28.1](https://github.com/advisories/GHSA-g7r4-m6w7-qqqr)
  and [Vitest including mocker 4.1.12](https://github.com/advisories/GHSA-qxg6-89mg-rqv8).
  jsdom 27.0.1 accepts [parse5 8.1.1](https://github.com/advisories/GHSA-wp8c-jm64-5g84).
  typescript-eslint 8.73.0 accepts [minimatch 11.0.10](https://github.com/advisories/GHSA-3924-r96c-gp9w).
  Scoped overrides stay within those parent ranges and leave ESLint's
  unaffected minimatch 3 branch alone.

Regenerate the npm lock from the previous lock using Node 22.24 and
`npm install --package-lock-only --ignore-scripts --no-audit --no-fund`
in frontend. Review the diff before clean installation. Check production
with `npm audit --omit=dev` and the complete tree with `npm audit`.
Reinstall the API requirements and repeat all gates including pip-audit.
Never treat a registry error, a skipped package or an older passing build
as a clean advisory report for the new dependency set.
