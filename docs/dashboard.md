# SmartSupply AI dashboard

The local workspace connects observed sales, stored forecasts, inventory replays and a weekly planning form. MA28 remains the reference. All stock positions and cost inputs are hypothetical. Gross bookings can include orders that were later cancelled. Availability, lost demand and actual customer fulfillment are unknown.

## Run locally

Use a local Docker Engine, CPython 3.12 and Node.js 22.12+ on the 22 line, 24 or 26. Use the existing Intel Mac Python environment or follow the [database setup](database.md#local-setup). Keep ports 8000 and 5173 free. No external credentials are needed. The first dependency and browser downloads need network access.

Start FastAPI and PostgreSQL in a terminal at the repository root.

```sh
source .venv-inventory/bin/activate
scripts/postgres-local demo
```

This loads two synthetic products. The UI explicitly identifies this release. To use the historical data, stop the demo with Ctrl+C and run `scripts/postgres-local uci-v2` instead. This requires the [private historical artifacts](database.md#audited-import) and can take several minutes. Each invocation migrates its own temporary database, imports the release and starts the server with a read-only login. Exiting disposes of that container.

Start Vite in another terminal.

```sh
cd frontend
# On the initial handoff only, resolve any missing lock from the pinned manifest.
test -f package-lock.json || npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ci --no-audit --no-fund
npm run dev
```

Visit [the dashboard](http://127.0.0.1:5173) and [the API schema](http://127.0.0.1:8000/docs). Preserve the generated lockfile in Git. Review its dependency URLs and integrity entries before publication. Use npm ci for subsequent installs. Node packages are local to the frontend. The Python CLI does not need Node.

## Boundaries

| Component | Responsibility |
| --- | --- |
| React 18 and strict TypeScript | Reusable controls, separated view state and response contracts |
| React Router 7 | Deep links for products and selected SKUs, browser history |
| TanStack Query 5 | Request cancellation, snapshot-scoped caching, grouped queries, mutation and retry state |
| Recharts 2 and Lucide | SVG charts and navigation symbols without external image services |
| Vite 7 | Local loopback server and bundle. The proxy preserves the request host so the API can check same-origin requests. |
| ESLint 9, Vitest 4 and Testing Library | Static checks and browser-like component interactions with small explicit fixtures |
| Playwright | Desktop and mobile Chromium checks with a real local API and disposable database |

The manifest pins direct versions. TypeScript contracts cover the fields used by the views. The client calls relative URLs, with an optional server-side `SS_API_URL` override restricted to local HTTP endpoints. The default is `http://127.0.0.1:8000`. Keep credentials out of browser configuration. URL paths, product identifiers and snapshot keys preserve case. The API remains anonymous and local.

The app checks readiness and snapshot identity every 30 seconds. Queries use a one-minute freshness window. A release change remounts the workspace with separate cache keys. Mismatched responses are rejected. An API outage can leave previously loaded results visible with a warning. A refresh reloads the workspace and discards unsaved inputs. The client never switches to demo data on failure.

## Guided review

1. **Overview** shows distinct products and gross units through the partial 9 December 2011. The time series ends on 8 December by default. Forecast count sums the per-study, per-model case counts, including repeated forecasts in different studies. The service ring shows the selected policy in the base simulation. The table summarizes final errors or the synthetic example.
2. **Product explorer** pages through twelve SKUs at a time. Browse the frozen historical ABC cohort or jump directly to an exact ID, independently of the current filter. Open `85123A` on UCI or `10001` on the demo. Product details provide separate sales and forecast pagination and links to the planner.
3. **Sales analytics** accepts a product, start and end dates, daily or seven-day buckets. Empty intervals are omitted. The final bucket may be shorter. The data table shows the number of dates with records. The chart follows the order of returned buckets, so adjacent marks may span a gap. Empty sales totals display a dash. Including December 9 displays a warning.
4. **Forecasting** compares a selected model's weekly predictions with recorded units. The metric table covers all eligible products in one study. Select baselines, supervised validation, model selection or the frozen final evaluation separately. Per-study models come from the API. Hybrid improved validation MAE but failed the preregistered final criteria. See [the final evaluation](model-evaluation.md).
5. **Inventory simulator** compares persisted scenario outcomes. Select a policy to see sensitivity across all available scenarios. The scatter plot relates cost to fill rate. Cost uses simulated currency units. Shortage weeks count product-weeks with unmet requests. Orders are counts and receipts are units. See [scenario assumptions](inventory-optimization.md).
6. **Replenishment planner** posts a post-receipt position at a supported Thursday close. Review, forecast horizon and the eight origins follow the [API contract](api.md#stateless-replenishment). The server provides the suggested quantity, safety stock, timing, protocol and fallback status. Editing inputs clears old advice. No purchase action exists.

### Evidence for manual comparison

The following values come from the reviewed local UCI release. They can be used to check a running dashboard. They are never substituted for a failed HTTP response.

| Check | Expected value |
| --- | --- |
| Whole release | 3,919 products, 5,629,298 gross units, 622,738 stored forecast rows |
| Gross units through 8 December | 5,535,360 in 54 weekly buckets from 1 December 2010 |
| SKU 85123A through 8 December | 41,641 gross units, historical class A |
| SKU 85123A, four final target weeks in order | 1,295, 893, 830 and 770 recorded units |
| Base Buffered fill | 85.13% simulated |
| SKU 85123A, 15 September 2011, 1,090 units on hand, Buffered defaults | MA28 526.25 units, safety stock 2,152, suggested quantity 2,115, estimated arrival 23 September |

## Reproduce the checks

Stop manual servers first. Playwright starts Vite, FastAPI and a new PostgreSQL container per run. It refuses to attach to a server already on those ports. Use the activated development environment so the child process inherits the Python path.

```sh
source .venv-inventory/bin/activate
python -m pip check
python -m ruff check .
python -m ruff format --check .
scripts/ml-python -m pytest -q
scripts/postgres-local test
cd frontend
npm ci --no-audit --no-fund
npm run typecheck
npm run lint
npm test
npm run build
npx --no-install playwright install chromium
npm run e2e
SS_E2E=uci-v2 npm run e2e
```

The browser checks use 1440 × 1000 and 390 × 844 viewports. They inspect product lookup via Enter, mobile menu focus, dates and quantities against HTTP, forecast outcomes, inventory scenarios, a stock warning and advice. They also check horizontal page overflow. Review the resulting PNGs under `data/quality/dashboard/{demo,uci-v2}/{desktop,mobile}/`. These local files can contain product-level history and stay outside Git. Only publish reviewed, non-sensitive screenshots. CI uses the synthetic release and never downloads UCI data.

Keyboard review should include the skip link, focus order, Escape in mobile navigation, chart data tables, form error recovery and tabbing inside scrollable tables. Browser checks do not replace a manual visual or accessibility review.
