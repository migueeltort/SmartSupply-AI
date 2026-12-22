# Local container runbook

## Candidate after the blocked Debian run

Read the [scan assessment](image-review.md) before upgrading. The new
default project is smartsupply-alpine. The database uses pg16_alpine rather
than the prior pgdata volume. Preserve the old Compose files, roles, secrets,
volume and backup. Stop the old project using its original configuration
before reusing its port. Use a new project name even with the UCI overlay.
Never point this image at an existing Debian volume. Restore from a logical
dump into a new project or import authorized artifacts from scratch.
The demo and UCI checks use fresh random projects.

## First start

Use a local Linux Docker engine or Docker Desktop with Compose v2 or newer,
OpenSSL, a POSIX shell and a free loopback port. Run from a clean checkout.
The synthetic demo requires no host Python, Node environment or historical files.

```sh
scripts/stack-init && docker compose up --build -d
docker compose ps -a
curl -fsS http://127.0.0.1:8080/ready
```

Open [the dashboard](http://127.0.0.1:8080) or [Swagger](http://127.0.0.1:8080/docs).
Swagger UI may need internet access for its upstream assets. Two completed
jobs with exit code zero are expected. The demo has two synthetic products,
294 daily rows and 305 rows across nine application tables. Try 10001.

```sh
curl -fsS http://127.0.0.1:8080/api/v1/products
curl -fsS -H 'Content-Type: application/json' -H 'Origin: http://127.0.0.1:8080' \
  -d '{"product_id":"10001","observation_date":"2011-09-15","inventory_on_hand":0}' \
  http://127.0.0.1:8080/api/v1/inventory/recommendations
```

An explicit local port override is available through SS_WEB_PORT. Use the same
value on subsequent commands. COMPOSE_PROJECT_NAME controls the isolated
volume, networks and image names. SS_IMAGE_TAG defaults to local. Never run
two stacks on the same host port. No service needs cloud credentials.

## Historical mode

Use only the six authorized CSVs described by the [release contract](database.md).
Keep the original file layout. Ensure the container user can read those files.
The overlay refuses missing sources. It mounts each file read-only into the
import job. A separate project keeps the historical volume distinct.

```sh
scripts/stack-init
export SS_WEB_PORT=8081
docker compose -p ss-uci-alpine -f compose.yaml -f compose.uci.yaml up -d --build
docker compose -p ss-uci-alpine -f compose.yaml -f compose.uci.yaml logs seed
curl -fsS http://127.0.0.1:8081/api/v1/models
unset SS_WEB_PORT
```

Use the same project, port and files for subsequent operations. The importer
validates hashes against reviewed reports, uses a transaction and an advisory
lock and refuses a different fingerprint under an existing snapshot key.
Repeated imports report unchanged rows. Immutable triggers still apply.
MA28 forecasts gross recorded bookings. Inventory policies use simulated
parameters. This process neither retrains models nor places orders.

## Operations and failure recovery

```sh
docker compose config -q
docker compose logs --tail 60 migrate seed api web
docker compose exec db pg_isready -U postgres -d smartsupply_dev
docker compose restart api web
docker compose stop
docker compose up -d
docker compose down
```

Stopping or bringing the stack down preserves the named volume. Do not prune
volumes. A failed migration or seed blocks new API startup. Inspect the failed
job before retrying. A live API reports /health even if /ready returns 503.
Nginx can serve the static shell during an API outage. Check /ready and the
dashboard connection indicator before using data. Do not regenerate credentials
for an existing database. Restore the original files from secure storage or
coordinate a database password rotation. Initialization SQL runs on first
cluster creation only.

### Backup and restore rehearsal

Backups can contain restricted historical information. Keep them outside
version control, encrypt them in storage and restrict access. With the demo
running, create a unique backup and restore **only to a new project**.

```sh
set -eu
umask 077
backup=$(mktemp .local-stack/backup.XXXXXXXX)
docker compose exec -T db pg_dump -U postgres -d smartsupply_dev -Fc > "$backup"
docker compose exec -T db pg_restore --list < "$backup" >/dev/null
export SS_WEB_PORT=18081
restore="restore-$(openssl rand -hex 6)"
docker compose -p "$restore" up --build -d --wait db
docker compose -p "$restore" exec -T db pg_restore --exit-on-error --single-transaction \
  --no-owner --no-acl --role=ss_owner -U postgres -d smartsupply_dev < "$backup"
docker compose -p "$restore" up --build -d
docker compose -p "$restore" logs seed
curl -fsS http://127.0.0.1:18081/ready
docker compose -p "$restore" exec -T db psql -U postgres -d smartsupply_dev \
  -c 'SELECT snapshot, fingerprint, imported_at FROM snapshots'
docker compose -p "$restore" stop
unset SS_WEB_PORT
```

Compare fingerprints, counts and seed output with the source. Never restore
over a running volume. For UCI use the historical overlay throughout.
Restore schema grants by rerunning the migration job. Retain the previous
volume and matching application images until the replacement passes checks.
An incompatible schema requires a separate restored volume.

## Boundaries and credentials

- Only Nginx publishes a port, on 127.0.0.1. It serves the SPA on reload,
  caches hashed assets for a year and revalidates the shell via no-store.
  It preserves the original Host and Origin for FastAPI, rejects nonlocal
  hosts and forwards the API, readiness and documentation routes. No wildcard
  CORS or trusted forwarded headers. Logs omit bodies and query strings.
- Python 3.12 Alpine installs pinned binary runtime packages in a separate
  stage. The image carries application code, migrations and small integrity
  reports. No ML training wheels, host virtual environments or raw records.
  The Node 22 stage runs npm ci, type checking, Vite and the Phase 10 budget
  gates. Only static output and configuration reach Nginx.
- Application processes run as UID 10001 and 101. PostgreSQL uses UID 70
  on the Alpine image. All services drop Linux capabilities, restrict process
  and memory growth and use read-only roots with temporary writable paths.
  The API entrypoint replaces its shell for signal delivery. The app allows
  15 seconds for graceful requests before the 25-second container deadline.
- The private .local-stack/secrets directory holds four generated local
  files. Keep this directory at 0700. Each file is readable across container
  UIDs because Compose uses file mounts. Only the database sees all four.
  SS_DB_PASSWORD is set at process start from the assigned file. The API
  receives only ss_reader. ss_owner runs Alembic. ss_import can SELECT and
  INSERT study rows. The web service has no database access or credentials.
  Docker administrators and processes with equivalent access remain trusted.
- Versioned base tags and signed Alpine packages allow OS refreshes. Content can
  change between builds. Archive the measured image IDs, SBOMs and hashes.
  Pin reviewed manifest digests before a release. Public access still requires
  authentication, authorization, TLS, managed secrets, traffic limits, network
  controls, centralized monitoring and tested recovery procedures.

## Verification and release gates

Activate the [development environment](dashboard.md), with Node 22, Chromium
and HTTPX installed. Reserve 18080. Both checks use a random project and
retain its volume. The second requires local historical artifacts.

```sh
scripts/check-stack demo
scripts/check-stack uci-v2
```

The runner validates Compose, measures a layer-cache-disabled build and a
cached build, times readiness and restart, checks role grants and exposed
ports, tests both browser profiles and replays the release. It interrupts only
its own database and API. It records docker stats after the browser workload,
uncompressed image bytes and image IDs. It reloads the locally archived
application images, recreates the two application services under a rehearsal
tag and checks identity, snapshot continuity and HTTP behavior. This verifies
image restoration within one schema version. It does not test a schema rollback.

The first build may reuse downloaded base layers. Timings are wall seconds.
A stats snapshot is not a peak measurement. Phase 10 ASGI budgets are measured
separately. Original measurements are in the [scan assessment](image-review.md).
The Alpine candidate requires another run.

The local evidence directory .local-stack/sscheck-* contains logs, tar files,
CycloneDX inventories, findings.md and Trivy JSON for API, web and PostgreSQL. Reserve
several GB of disk. The scanner reads saved images without the Docker socket.
It requires vulnerability database downloads. Empty inventories, scanner
errors, HIGH and CRITICAL findings block release, including unfixed findings.
Review every remaining finding by affected component, fix availability and
reachability. Assign an owner and review date before acceptance. No severity exceptions are permitted. Prefer a patched base or compatible
package update and rerun all checks. Keep pip-audit and both npm scopes green.

CI runs the synthetic stack only. It never pushes images. Evidence on hosted
runners is ephemeral. Keep the checks and containers jobs required in branch
protection. Neither a green workflow nor loopback binding authorizes public
deployment.
