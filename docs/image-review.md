# Phase 11 image assessment

## Alpine verification on 2026-12-22

Local linux/amd64 evidence from demo `sscheck-3db25b27ea5d` and UCI
`sscheck-37e2402c52f9`. Both runs passed the existing image gate.
Publication and CI review remain pending. The 206 passing test executions
comprise 159 Python, 14 PostgreSQL, 21 Vitest, four local browser runs and
four container browser runs per dataset. The three dependency audits
reported no findings. Entry JavaScript remained 76.38 kB gzip.

| Image | Alpine | Demo bytes | UCI bytes | APK / Python components | Critical / high / medium / low / unknown |
|---|---|---:|---:|---:|---|
| PostgreSQL | 3.25.1 | 439490152 | 439490151 | 45 / 0 | 0 / 0 / 0 / 0 / 0 |
| API | 3.25.1 | 145638475 | 145638463 | 38 / 23 | 0 / 0 / 0 / 0 / 0 |
| Web | 3.24.4 | 104018008 | 104017995 | 71 / 0 | 0 / 0 / 0 / 0 / 0 |

| Run | Build without layer reuse (s) | Cached (s) | Fresh volume to ready (s) | Recovery (s) |
|---|---:|---:|---:|---:|
| Original demo | 39 | 3 | 21 | 13 |
| Alpine demo | 41 | 3 | 24 | 17 |
| Alpine UCI | 40 | 4 | 172 | 18 |

These are single observations. Base images may already be local.
The original run stopped before UCI. No UCI speed comparison is available.
The role restrictions, unprivileged services, outage responses and recovery
checks passed. Snapshot identity, fingerprint and import timestamp survived
restart and application image reload. Reimport counted 305 demo and
1,054,057 UCI rows across nine tables with zero inserts, updates or rejects.
The input fingerprint and database counts do not constitute a row-by-row
checksum of stored values.

### Scope of the zero findings

Trivy 0.76.0 identified the OS and enumerated the APKs in both runs.
The saved OCI indexes resolved to the scanned amd64 image configurations.
The [Alpine release schedule](https://alpinelinux.org/releases/) lists
3.25 as supported and [SecDB](https://secdb.alpinelinux.org/v3.25/)
publishes main and community feeds. Alpine 3.24 has main support only.
The [0.76.2 detector](https://raw.githubusercontent.com/aquasecurity/trivy/v0.76.2/pkg/detector/ospkg/alpine/alpine.go)
and [0.77.0 detector](https://raw.githubusercontent.com/aquasecurity/trivy/v0.77.0/pkg/detector/ospkg/alpine/alpine.go)
use the OS minor version when repository detection returns an empty string.
Both lifecycle tables end at 3.24. Upgrading to 0.77.0 alone would leave
the lifecycle warning unresolved. The original scan used 0.76.0.

A read-only inspection of the local Trivy schema 2 cache updated on
2026-12-21 at 19:15 UTC found 831 source keys and 11,874 advisory entries
in the exact `alpine 3.25` bucket. The 3.24 bucket held 784 keys and
11,433 entries. Joining UCI CycloneDX source names to those buckets yielded
330 historical entries for PostgreSQL, 256 for API and 760 for web.
No listed fix exceeded the installed source version in this cross-check.
The cache timestamps bracket the scans, but the original reports did not
record a database digest. This evidence supports coverage of known package
advisories within that snapshot. It cannot certify completeness of vendor
feeds, separately compiled binaries or future updates. Keep the high and
critical gate and refresh the database on each release check.

## Original run and release decision

Local demo project `sscheck-434bf2a42756`, 2026-12-22, linux/amd64, Trivy
0.76.0. That build was blocked. The three IDs in the log describe OCI
indexes. Each saved index resolved to the corresponding amd64 manifest and
configuration ID from the scan. The CycloneDX reports list 161 database,
130 API and 72 web components. No private artifacts are needed in Git.

The 1,080 package findings represent 318 distinct advisory IDs across the
stack. A finding is one Trivy row. Several installed packages can share a
source library and advisory. The 211 high or critical rows all block release.
Availability means Trivy supplied a FixedVersion for that target, without
assuming that a newer package is actually installable or that a specific
code path is reachable.

| Image | Critical | High | Medium | Low | Unknown | With fix | Without listed fix | Blocking without fix |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| PostgreSQL | 4 | 119 | 311 | 205 | 23 | 66 | 596 | 93 |
| API | 2 | 77 | 182 | 119 | 19 | 7 | 392 | 79 |
| Web | 0 | 9 | 7 | 3 | 0 | 19 | 0 | 0 |

## Alternatives and residual risks before changing runtimes

- PostgreSQL 16.16 on Debian 12.15 has 93 blocking OS rows without a listed
  fix, including SQLite, libxml2, zlib and four Kerberos packages. The other
  30 blockers are in the Go toolchain embedded in gosu. A Bookworm package
  refresh alone cannot resolve the reported set. The official 16-trixie
  variant retains glibc but changes locale data and still ships the helper.
  It is an alternative if musl compatibility fails, subject to a fresh scan.
- Evaluate the official [16.16 Alpine variant](https://github.com/docker-library/postgres/blob/master/16/alpine3.25/Dockerfile)
  on a **different volume**. It uses UID/GID 70 instead of 999. Its
  [entrypoint](https://github.com/docker-library/postgres/blob/master/docker-entrypoint.sh)
  needs gosu only for root startup. The derived image must run directly as
  postgres. Remove the unused executable and alias from its runtime.
  Keep PostgreSQL 16, PGDATA, SCRAM, SQL roles, migrations and grants.
  Use UTF8 and C ordering for new clusters. [Collations](https://www.postgresql.org/docs/16/locale.html)
  and extension availability may differ. ASCII SKU page order can change.
  Never mount or change permissions on old data directories. Use logical
  dump and restore into a fresh cluster for any data that must be retained.
  Review ordering, indexes, extensions, counts and fingerprints before use.
- The API shares the Debian SQLite and zlib critical rows. A slim Trixie
  image would preserve manylinux compatibility but has no verified clean
  scan here. Evaluate the official Python 3.12 Alpine variant instead.
  [Psycopg binary 3.2.9](https://pypi.org/project/psycopg-binary/3.2.9/#files)
  publishes a CPython 3.12 musllinux x86_64 wheel. Require binary wheels
  for the whole graph and import native drivers during the image build.
  Remove pip from runtime and use Mako 1.4.3 above the reported 1.4.2 fix.
- Web findings concern three BusyBox packages and zlib. Stay on Nginx
  1.30.9 and Alpine 3.24, refresh signed packages within that branch and
  check package floors. The earlier npm and pip audits covered a different
  scope from the operating system and installed image scan.
- Unknown severity and vendor statuses such as fix_deferred and will_not_fix
  remain reportable. Changing distribution changes package coverage. It does
  not establish a clean scan. The maintainer must review all remaining rows
  before approval. No exception, suppression or lower threshold is permitted.
  The candidate needs full build, runtime, browser and scan evidence.

## Verified baseline, before remediation

158 Python tests, 14 PostgreSQL tests, 21 Vitest tests and both original
browser profiles on both releases passed. Production and full npm audits
and pip-audit passed. The entry bundle was 76.38 kB gzip. The separate
historical PostgreSQL benchmark measured weekly sales p95 228.76 ms and
peak Python RSS 78.09 MiB. This was outside the containerized dashboard.

The demo passed all four container browser tests in 14.1 s, same-origin
advice, privilege, outage, restart, image reload and snapshot checks. The
repeat import preserved 305 rows with zero inserts, updates or rejects.
No-cache build 39 s, cached build 3 s, first readiness 21 s, recovery 13 s.
The image gate stopped the workflow before the containerized UCI run.

| Image | Bytes from Docker inspect | Post-browser Docker memory sample (MiB) | CPU sample |
|---|---:|---:|---:|
| PostgreSQL | 641665873 | 35.32 | 0.15% |
| API | 242716021 | 69.88 | 0.52% |
| Web | 102195960 | 3.875 | 0.00% |

These are single docker stats samples, not peaks. The original reports stay
local. Reproduce the package tables with
`python scripts/image-findings.py .local-stack/sscheck-434bf2a42756`.

## Package breakdown by critical, high, medium, low and unknown severity

### db.scan.json — 662 rows, 300 unique IDs

SHA-256 `3100d2cc5fafe2d8ea16e08faaa92b76b050c1bc11d5976eed04e7dc52651ecb`

| Package | Installed | Status | Fixed versions | C | H | M | L | U |
|---|---|---|---|---:|---:|---:|---:|---:|
| apt | 2.6.2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| bash | 5.2.15-2+b13 | affected | — | 0 | 0 | 0 | 1 | 0 |
| bsdutils | 1:2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| bsdutils | 1:2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| coreutils | 9.1-1 | affected | — | 0 | 0 | 0 | 4 | 0 |
| coreutils | 9.1-1 | will_not_fix | — | 0 | 0 | 0 | 1 | 0 |
| dash | 0.5.12-2 | affected | — | 0 | 0 | 0 | 2 | 0 |
| diffutils | 1:3.8-4 | affected | — | 0 | 0 | 0 | 1 | 0 |
| dirmngr | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| dirmngr | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| dmsetup | 2:1.02.185-2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| dpkg | 1.21.23 | fix_deferred | — | 0 | 1 | 0 | 0 | 0 |
| gcc-12-base | 12.2.0-14+deb12u1 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gcc-12-base | 12.2.0-14+deb12u1 | fix_deferred | — | 0 | 0 | 3 | 1 | 0 |
| gnupg | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gnupg | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gnupg-l10n | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gnupg-l10n | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gnupg-utils | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gnupg-utils | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| golang.org/x/sys | v0.1.0 | fixed | 0.44.0 | 0 | 0 | 0 | 1 | 0 |
| gpg | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpg | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gpg-agent | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpg-agent | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gpg-wks-client | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpg-wks-client | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gpg-wks-server | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpg-wks-server | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gpgconf | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpgconf | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gpgsm | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpgsm | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gpgv | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpgv | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gzip | 1.12-1 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| less | 590-2.1~deb12u2 | affected | — | 0 | 0 | 1 | 0 | 0 |
| libacl1 | 2.3.1-3 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libapparmor1 | 3.0.8-3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libapt-pkg6.0 | 2.6.2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libattr1 | 1:2.5.1-4 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libblkid1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libblkid1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libbz2-1.0 | 1.0.8-5+b1 | affected | — | 0 | 0 | 1 | 0 | 0 |
| libc-bin | 2.36-9+deb12u15 | affected | — | 0 | 0 | 13 | 9 | 0 |
| libc-bin | 2.36-9+deb12u15 | fix_deferred | — | 0 | 0 | 9 | 0 | 0 |
| libc-l10n | 2.36-9+deb12u15 | affected | — | 0 | 0 | 13 | 9 | 0 |
| libc-l10n | 2.36-9+deb12u15 | fix_deferred | — | 0 | 0 | 9 | 0 | 0 |
| libc6 | 2.36-9+deb12u15 | affected | — | 0 | 0 | 13 | 9 | 0 |
| libc6 | 2.36-9+deb12u15 | fix_deferred | — | 0 | 0 | 9 | 0 | 0 |
| libcryptsetup12 | 2:2.6.1-4~deb12u2 | fix_deferred | — | 0 | 1 | 5 | 0 | 0 |
| libdevmapper1.02.1 | 2:1.02.185-2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libfdisk1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libfdisk1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libgcc-s1 | 12.2.0-14+deb12u1 | affected | — | 0 | 0 | 2 | 1 | 0 |
| libgcc-s1 | 12.2.0-14+deb12u1 | fix_deferred | — | 0 | 0 | 3 | 1 | 0 |
| libgcrypt20 | 1.10.1-3+deb12u1 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libgnutls30 | 3.7.9-2+deb12u7 | affected | — | 0 | 0 | 0 | 6 | 0 |
| libgnutls30 | 3.7.9-2+deb12u7 | fix_deferred | — | 0 | 0 | 3 | 0 | 0 |
| libgssapi-krb5-2 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libgssapi-krb5-2 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libip4tc2 | 1.8.9-2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libk5crypto3 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libk5crypto3 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libkrb5-3 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libkrb5-3 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libkrb5support0 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libkrb5support0 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libldap-2.5-0 | 2.5.13+dfsg-5 | affected | — | 0 | 1 | 0 | 5 | 0 |
| libllvm19 | 1:19.1.7-3~deb12u1 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libllvm19 | 1:19.1.7-3~deb12u1 | will_not_fix | — | 0 | 0 | 0 | 1 | 0 |
| liblzma5 | 5.4.1-1+deb12u2 | affected | — | 0 | 0 | 0 | 0 | 3 |
| libmount1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libmount1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libncursesw6 | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| libp11-kit0 | 0.24.1-2 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libpam-modules | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam-modules | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam-modules | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libpam-modules-bin | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam-modules-bin | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam-modules-bin | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libpam-runtime | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam-runtime | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam-runtime | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libpam0g | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam0g | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam0g | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libperl5.36 | 5.36.0-7+deb12u4 | affected | — | 0 | 0 | 7 | 2 | 0 |
| libperl5.36 | 5.36.0-7+deb12u4 | fix_deferred | — | 0 | 1 | 3 | 0 | 0 |
| libsasl2-2 | 2.1.28+dfsg-10+deb12u1 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libsasl2-modules-db | 2.1.28+dfsg-10+deb12u1 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libseccomp2 | 2.5.4-1+deb12u1 | affected | — | 0 | 0 | 0 | 0 | 7 |
| libsmartcols1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libsmartcols1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libsqlite3-0 | 3.40.1-2+deb12u2 | affected | — | 1 | 5 | 11 | 3 | 9 |
| libsqlite3-0 | 3.40.1-2+deb12u2 | fix_deferred | — | 0 | 2 | 2 | 1 | 0 |
| libssl3 | 3.0.22-1~deb12u2 | affected | — | 0 | 0 | 3 | 4 | 0 |
| libstdc++6 | 12.2.0-14+deb12u1 | affected | — | 0 | 0 | 2 | 1 | 0 |
| libstdc++6 | 12.2.0-14+deb12u1 | fix_deferred | — | 0 | 0 | 3 | 1 | 0 |
| libsystemd-shared | 252.39-1~deb12u2 | affected | — | 0 | 0 | 0 | 4 | 0 |
| libsystemd-shared | 252.39-1~deb12u2 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libsystemd0 | 252.39-1~deb12u2 | affected | — | 0 | 0 | 0 | 4 | 0 |
| libsystemd0 | 252.39-1~deb12u2 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libtasn1-6 | 4.19.0-2+deb12u1 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libtinfo6 | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| libudev1 | 252.39-1~deb12u2 | affected | — | 0 | 0 | 0 | 4 | 0 |
| libudev1 | 252.39-1~deb12u2 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libuuid1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libuuid1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libxml2 | 2.9.14+dfsg-1.3~deb12u6 | affected | — | 0 | 0 | 0 | 3 | 1 |
| libxml2 | 2.9.14+dfsg-1.3~deb12u6 | fix_deferred | — | 1 | 6 | 7 | 0 | 0 |
| libxslt1.1 | 1.1.35-1+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libxslt1.1 | 1.1.35-1+deb12u4 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| locales | 2.36-9+deb12u15 | affected | — | 0 | 0 | 13 | 9 | 0 |
| locales | 2.36-9+deb12u15 | fix_deferred | — | 0 | 0 | 9 | 0 | 0 |
| login | 1:4.13.1+dfsg1-0+deb12u1 | affected | — | 0 | 0 | 0 | 3 | 0 |
| mount | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| mount | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| ncurses-base | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| ncurses-bin | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| openssl | 3.0.22-1~deb12u2 | affected | — | 0 | 0 | 3 | 4 | 0 |
| passwd | 1:4.13.1+dfsg1-0+deb12u1 | affected | — | 0 | 0 | 0 | 3 | 0 |
| perl | 5.36.0-7+deb12u4 | affected | — | 0 | 0 | 7 | 2 | 0 |
| perl | 5.36.0-7+deb12u4 | fix_deferred | — | 0 | 1 | 3 | 0 | 0 |
| perl-base | 5.36.0-7+deb12u4 | affected | — | 0 | 0 | 7 | 2 | 0 |
| perl-base | 5.36.0-7+deb12u4 | fix_deferred | — | 0 | 1 | 3 | 0 | 0 |
| perl-modules-5.36 | 5.36.0-7+deb12u4 | affected | — | 0 | 0 | 7 | 2 | 0 |
| perl-modules-5.36 | 5.36.0-7+deb12u4 | fix_deferred | — | 0 | 1 | 3 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.24.11, 1.25.5 | 0 | 1 | 1 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.24.12, 1.25.6 | 0 | 1 | 2 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.24.13, 1.25.7, 1.26.0-rc.3 | 1 | 0 | 0 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.24.8, 1.25.2 | 0 | 0 | 8 | 1 | 0 |
| stdlib | v1.24.6 | fixed | 1.24.9, 1.25.3 | 0 | 0 | 1 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.25.10, 1.26.3 | 0 | 5 | 3 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.25.11, 1.26.4 | 0 | 2 | 1 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.25.12, 1.26.5, 1.27.0-rc.2 | 0 | 1 | 1 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.25.13, 1.26.6, 1.27.0-rc.3 | 0 | 7 | 0 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.25.8, 1.26.1 | 0 | 1 | 1 | 1 | 0 |
| stdlib | v1.24.6 | fixed | 1.25.9, 1.26.2 | 0 | 3 | 3 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.26.10, 1.27.3 | 0 | 1 | 0 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.26.11, 1.27.4 | 0 | 0 | 1 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.26.12, 1.27.5 | 0 | 4 | 1 | 0 | 0 |
| stdlib | v1.24.6 | fixed | 1.26.9, 1.27.2 | 0 | 3 | 9 | 1 | 0 |
| systemd | 252.39-1~deb12u2 | affected | — | 0 | 0 | 0 | 4 | 0 |
| systemd | 252.39-1~deb12u2 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| sysvinit-utils | 3.06-4 | affected | — | 0 | 0 | 0 | 1 | 0 |
| tar | 1.34+dfsg-1.2+deb12u1 | affected | — | 0 | 0 | 1 | 2 | 0 |
| tar | 1.34+dfsg-1.2+deb12u1 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| util-linux | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| util-linux | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| util-linux-extra | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| util-linux-extra | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| xz-utils | 5.4.1-1+deb12u2 | affected | — | 0 | 0 | 0 | 0 | 3 |
| zlib1g | 1:1.2.13.dfsg-1+deb12u1 | will_not_fix | — | 1 | 0 | 0 | 0 | 0 |

### api.scan.json — 399 rows, 204 unique IDs

SHA-256 `18ef9e1700b6db682a3b39b52135f00b8e063a39e24495e4652ce3d843d31a41`

| Package | Installed | Status | Fixed versions | C | H | M | L | U |
|---|---|---|---|---:|---:|---:|---:|---:|
| Mako | 1.3.12 | fixed | 1.4.2 | 0 | 0 | 1 | 0 | 0 |
| apt | 2.6.2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| bash | 5.2.15-2+b13 | affected | — | 0 | 0 | 0 | 1 | 0 |
| bsdutils | 1:2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| bsdutils | 1:2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| coreutils | 9.1-1 | affected | — | 0 | 0 | 0 | 4 | 0 |
| coreutils | 9.1-1 | will_not_fix | — | 0 | 0 | 0 | 1 | 0 |
| dash | 0.5.12-2 | affected | — | 0 | 0 | 0 | 2 | 0 |
| diffutils | 1:3.8-4 | affected | — | 0 | 0 | 0 | 1 | 0 |
| dpkg | 1.21.23 | fix_deferred | — | 0 | 1 | 0 | 0 | 0 |
| gcc-12-base | 12.2.0-14+deb12u1 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gcc-12-base | 12.2.0-14+deb12u1 | fix_deferred | — | 0 | 0 | 3 | 1 | 0 |
| gpgv | 2.2.40-1.1+deb12u2 | affected | — | 0 | 0 | 2 | 1 | 0 |
| gpgv | 2.2.40-1.1+deb12u2 | fix_deferred | — | 0 | 0 | 0 | 2 | 0 |
| gzip | 1.12-1 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libacl1 | 2.3.1-3 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libapt-pkg6.0 | 2.6.2 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libattr1 | 1:2.5.1-4 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libblkid1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libblkid1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libbz2-1.0 | 1.0.8-5+b1 | affected | — | 0 | 0 | 1 | 0 | 0 |
| libc-bin | 2.36-9+deb12u15 | affected | — | 0 | 0 | 13 | 9 | 0 |
| libc-bin | 2.36-9+deb12u15 | fix_deferred | — | 0 | 0 | 9 | 0 | 0 |
| libc6 | 2.36-9+deb12u15 | affected | — | 0 | 0 | 13 | 9 | 0 |
| libc6 | 2.36-9+deb12u15 | fix_deferred | — | 0 | 0 | 9 | 0 | 0 |
| libgcc-s1 | 12.2.0-14+deb12u1 | affected | — | 0 | 0 | 2 | 1 | 0 |
| libgcc-s1 | 12.2.0-14+deb12u1 | fix_deferred | — | 0 | 0 | 3 | 1 | 0 |
| libgcrypt20 | 1.10.1-3+deb12u1 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libgnutls30 | 3.7.9-2+deb12u7 | affected | — | 0 | 0 | 0 | 6 | 0 |
| libgnutls30 | 3.7.9-2+deb12u7 | fix_deferred | — | 0 | 0 | 3 | 0 | 0 |
| libgssapi-krb5-2 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libgssapi-krb5-2 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libk5crypto3 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libk5crypto3 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libkrb5-3 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libkrb5-3 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libkrb5support0 | 1.20.1-2+deb12u5 | affected | — | 0 | 15 | 9 | 4 | 0 |
| libkrb5support0 | 1.20.1-2+deb12u5 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| liblzma5 | 5.4.1-1+deb12u2 | affected | — | 0 | 0 | 0 | 0 | 3 |
| libmount1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libmount1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libncursesw6 | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| libp11-kit0 | 0.24.1-2 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| libpam-modules | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam-modules | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam-modules | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libpam-modules-bin | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam-modules-bin | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam-modules-bin | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libpam-runtime | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam-runtime | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam-runtime | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libpam0g | 1.5.2-6+deb12u3 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libpam0g | 1.5.2-6+deb12u3 | fix_deferred | — | 0 | 0 | 1 | 0 | 0 |
| libpam0g | 1.5.2-6+deb12u3 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libseccomp2 | 2.5.4-1+deb12u1 | affected | — | 0 | 0 | 0 | 0 | 7 |
| libsmartcols1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libsmartcols1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| libsqlite3-0 | 3.40.1-2+deb12u2 | affected | — | 1 | 5 | 11 | 3 | 9 |
| libsqlite3-0 | 3.40.1-2+deb12u2 | fix_deferred | — | 0 | 2 | 2 | 1 | 0 |
| libssl3 | 3.0.22-1~deb12u2 | affected | — | 0 | 0 | 3 | 4 | 0 |
| libstdc++6 | 12.2.0-14+deb12u1 | affected | — | 0 | 0 | 2 | 1 | 0 |
| libstdc++6 | 12.2.0-14+deb12u1 | fix_deferred | — | 0 | 0 | 3 | 1 | 0 |
| libsystemd0 | 252.39-1~deb12u2 | affected | — | 0 | 0 | 0 | 4 | 0 |
| libsystemd0 | 252.39-1~deb12u2 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libtasn1-6 | 4.19.0-2+deb12u1 | affected | — | 0 | 0 | 0 | 1 | 0 |
| libtinfo6 | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| libtirpc-common | 1.3.3+ds-1 | affected | — | 0 | 0 | 4 | 0 | 0 |
| libtirpc3 | 1.3.3+ds-1 | affected | — | 0 | 0 | 4 | 0 | 0 |
| libudev1 | 252.39-1~deb12u2 | affected | — | 0 | 0 | 0 | 4 | 0 |
| libudev1 | 252.39-1~deb12u2 | fix_deferred | — | 0 | 1 | 1 | 0 | 0 |
| libuuid1 | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| libuuid1 | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| login | 1:4.13.1+dfsg1-0+deb12u1 | affected | — | 0 | 0 | 0 | 3 | 0 |
| mount | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| mount | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| ncurses-base | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| ncurses-bin | 6.4-4 | affected | — | 0 | 1 | 1 | 1 | 0 |
| openssl | 3.0.22-1~deb12u2 | affected | — | 0 | 0 | 3 | 4 | 0 |
| passwd | 1:4.13.1+dfsg1-0+deb12u1 | affected | — | 0 | 0 | 0 | 3 | 0 |
| perl-base | 5.36.0-7+deb12u4 | affected | — | 0 | 0 | 7 | 2 | 0 |
| perl-base | 5.36.0-7+deb12u4 | fix_deferred | — | 0 | 1 | 3 | 0 | 0 |
| pip | 25.0.1 | fixed | 25.3 | 0 | 0 | 1 | 0 | 0 |
| pip | 25.0.1 | fixed | 26.0 | 0 | 0 | 0 | 1 | 0 |
| pip | 25.0.1 | fixed | 26.1 | 0 | 0 | 2 | 0 | 0 |
| pip | 25.0.1 | fixed | 26.1.2 | 0 | 0 | 1 | 0 | 0 |
| pip | 25.0.1 | fixed | 26.2.0 | 0 | 0 | 1 | 0 | 0 |
| sysvinit-utils | 3.06-4 | affected | — | 0 | 0 | 0 | 1 | 0 |
| tar | 1.34+dfsg-1.2+deb12u1 | affected | — | 0 | 0 | 1 | 2 | 0 |
| tar | 1.34+dfsg-1.2+deb12u1 | fix_deferred | — | 0 | 0 | 2 | 0 | 0 |
| util-linux | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| util-linux | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| util-linux-extra | 2.38.1-5+deb12u4 | affected | — | 0 | 0 | 0 | 2 | 0 |
| util-linux-extra | 2.38.1-5+deb12u4 | will_not_fix | — | 0 | 0 | 1 | 0 | 0 |
| zlib1g | 1:1.2.13.dfsg-1+deb12u1 | will_not_fix | — | 1 | 0 | 0 | 0 | 0 |

### web.scan.json — 19 rows, 7 unique IDs

SHA-256 `a61bf60694e62750de6e15750e72896fb3a22c2522c5fb5b845188ae3e6812d8`

| Package | Installed | Status | Fixed versions | C | H | M | L | U |
|---|---|---|---|---:|---:|---:|---:|---:|
| busybox | 1.37.0-r31 | fixed | 1.37.0-r32 | 0 | 1 | 0 | 0 | 0 |
| busybox | 1.37.0-r31 | fixed | 1.37.0-r33 | 0 | 1 | 0 | 0 | 0 |
| busybox | 1.37.0-r31 | fixed | 1.37.0-r34 | 0 | 0 | 1 | 0 | 0 |
| busybox | 1.37.0-r31 | fixed | 1.37.0-r35 | 0 | 1 | 1 | 1 | 0 |
| busybox-binsh | 1.37.0-r31 | fixed | 1.37.0-r32 | 0 | 1 | 0 | 0 | 0 |
| busybox-binsh | 1.37.0-r31 | fixed | 1.37.0-r33 | 0 | 1 | 0 | 0 | 0 |
| busybox-binsh | 1.37.0-r31 | fixed | 1.37.0-r34 | 0 | 0 | 1 | 0 | 0 |
| busybox-binsh | 1.37.0-r31 | fixed | 1.37.0-r35 | 0 | 1 | 1 | 1 | 0 |
| ssl_client | 1.37.0-r31 | fixed | 1.37.0-r32 | 0 | 1 | 0 | 0 | 0 |
| ssl_client | 1.37.0-r31 | fixed | 1.37.0-r33 | 0 | 1 | 0 | 0 | 0 |
| ssl_client | 1.37.0-r31 | fixed | 1.37.0-r34 | 0 | 0 | 1 | 0 | 0 |
| ssl_client | 1.37.0-r31 | fixed | 1.37.0-r35 | 0 | 1 | 1 | 1 | 0 |
| zlib | 1.3.2-r1 | fixed | 1.4-r0 | 0 | 0 | 1 | 0 | 0 |
