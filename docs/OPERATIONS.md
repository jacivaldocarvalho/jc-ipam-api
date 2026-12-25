# Operations Guide

## 1. Scope

This guide covers local Docker Compose operation, database migrations, health checks, diagnostics, backup handling, recovery behavior, test isolation, and continuous integration for JC IPAM API. It describes the implemented development workflow and does not claim production readiness.

## 2. Service Topology

```mermaid
flowchart LR
    Client["Local client"] -->|127.0.0.1:8001| API["api\nFastAPI / Uvicorn"]
    API -->|Compose network:5432| DB[("postgres\nPostgreSQL 17")]
    API -.->|Alembic| DB
    Test["postgres-test\nPostgreSQL 17"] -.->|127.0.0.1:5434\ncompose.test.yaml| TestClient["test process"]
```

| Service | Purpose | Published address |
| --- | --- | --- |
| `api` | FastAPI application | `127.0.0.1:8001` |
| `postgres` | Persistent application database | `127.0.0.1:${POSTGRES_PORT}`; default `5433` |
| `postgres-test` | Isolated integration-test database | `127.0.0.1:5434` |

The main stack stores PostgreSQL data in the `postgres_data` named volume. The test stack uses `tmpfs` and a separate Compose project, so it does not use the main volume.

## 3. Initial Setup and Lifecycle

Prerequisites are Docker Engine, Docker Compose v2, GNU Make, `curl`, and `jq`. Python 3.12+ and development requirements are also needed for local quality targets.

```bash
make setup
make build
make up
make health ready
make status
```

`make setup` refuses to overwrite an existing `.env` and creates it with restrictive permissions. `make up` runs `alembic upgrade head` in a one-off API container, then starts the stack with bounded Compose waits.

Normal stop and restart:

```bash
make down                 # preserves postgres_data
make restart              # restarts api and waits for readiness
make logs LOG_TAIL=100
make logs FOLLOW=1
```

Do not use `docker compose down -v` unless permanent local data removal is intended. Rebuild after application or dependency changes with `make build` followed by `make up`.

## 4. Migrations and Schema Checks

Apply the current migration through the API image:

```bash
make migrations
# `make migrate` is an alias
```

The migration creates PostgreSQL enums, `subnets`, `ip_addresses`, native `CIDR`/`INET` columns, foreign keys, unique constraints, a GiST exclusion constraint for overlapping CIDRs, and the IP subnet index. Take a backup before applying future schema changes.

The CI container job applies migrations before starting the API and runs `alembic check` to detect drift. The same check is available through `make drift` against the isolated test database.

## 5. Health, Readiness, and Availability

```bash
make health BASE_URL=http://127.0.0.1:8001
make ready BASE_URL=http://127.0.0.1:8001
make wait-ready READY_ATTEMPTS=30 READY_INTERVAL=2
```

`/health` is administrative liveness: it only proves the process can answer and returns HTTP 200. `/ready` is administrative database readiness: it executes `SELECT 1` and returns HTTP 503 when PostgreSQL is unavailable. Neither endpoint proves IP reachability, routing, transport health, or service availability in the real network.

The controlled PostgreSQL interruption evidence is:

| Condition | Liveness | Readiness | API restart needed? |
| --- | --- | --- | --- |
| Database available | 200 | 200 | No |
| PostgreSQL stopped | 200 | 503 | No |
| PostgreSQL restored | 200 | 200 | No |

The API recovered database connectivity without restarting the API. This is recovery from a transient database interruption, not failover or high availability. Compose health checks use `/health`, and an unhealthy status does not itself restart the container.

## 6. Diagnostics

```bash
make status
make logs LOG_TAIL=200
docker compose -p jc-ipam-api logs --tail=200 api postgres
docker compose -p jc-ipam-api ps -a
docker stats --no-stream
ss -ltnp | grep -E ':8001|:5433|:5434'
make count
make docs DOC_PATH=/openapi.json
```

Use `/docs`, `/redoc`, and `/openapi.json` to inspect the generated contract. `make count` reports `subnets` and `ip_addresses` counts. For a failed request, preserve the HTTP status and JSON error envelope; `409` indicates a conflict, `422` validation/domain policy failure, and `503` database unavailability.

```mermaid
flowchart TD
    Start["Operational symptom"] --> Live{"/health returns 200?"}
    Live -->|No| App["Inspect api status, ports, and logs"]
    Live -->|Yes| Ready{"/ready returns 200?"}
    Ready -->|No| DB["Inspect postgres status, logs, and pg_isready"]
    Ready -->|Yes| Request["Inspect endpoint, UUID, filters, and error body"]
    App --> Verify["Repeat bounded checks"]
    DB --> Verify
    Request --> Verify
```

## 7. Backups and Recovery

Create a private, custom-format logical backup:

```bash
make backup BACKUP_DIR=backups
```

The target creates a directory with mode `700`, a backup with mode `600`, refuses overwrites, rejects symlinked path components, keeps the output under `BACKUP_DIR`, and removes only its own partial file on failure. Backups can contain address plans and host metadata; keep them outside version control with restricted access.

Inspect a backup with PostgreSQL tooling:

```bash
docker compose -p jc-ipam-api exec -T postgres pg_restore --list \
  < backups/jc-ipam-YYYYMMDD-HHMMSS.dump
```

Restore only into an isolated database after verifying the target and backup. The repository does not provide a dedicated restore target. A full backup-and-restore drill has not been validated experimentally; backup creation and path-safety behavior are implemented, but integral restoration remains a documented operational procedure rather than a validated recovery result.

## 8. Test Isolation

```bash
make test-up
make test-migrate
make test-unit
make test-integration
make test-down
```

The test database is `jc_ipam_test` on host port `5434`, uses project `jc-ipam-test`, and stores data in `tmpfs`. `make check` starts it when needed, validates identity, checks migration drift, runs lint/format/dependency checks, executes tests with branch coverage, and cleans up a database it did not find already running.

## 9. Continuous Integration

```mermaid
flowchart LR
    Trigger["push / pull request / manual"] --> Quality["Python Quality and Tests"]
    Trigger --> Container["Container Build and Smoke Tests"]
    Quality --> Result["Baseline: 2/2 approved"]
    Container --> Result
```

The workflow has two jobs. The quality job installs pinned requirements, runs `make check`, uploads `coverage.json`, prints test database logs on failure, and tears down the test database. The container job validates Compose, builds the image, migrates PostgreSQL, runs HTTP smoke tests, checks migration drift, verifies UID 10001, `CapEff` zero, `NoNewPrivs` one, and runs `pip check`, then cleans up application resources.

Historical baseline evidence from 2026-12-24 is 120 tests, 635/635 statements, 86/86 branches, and CI 2/2, recorded at commit [`8bda5c146804766cd0b2e4eec6e808be9c8bbfb4`](https://github.com/jacivaldocarvalho/jc-ipam-api/commit/8bda5c146804766cd0b2e4eec6e808be9c8bbfb4) in [workflow run 51677422277](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/runs/51677422277). No new execution is claimed here. The failure-path log capture before cleanup is implemented in CI, but it has not been validated by a complete experimental failure run.

## 10. Limitations

There is no centralized log aggregation, metrics backend, distributed tracing, authentication, authorization, automatic failover, network-device configuration, or reachability monitoring. The operational procedures are local-development procedures and require environment-specific hardening before use in an untrusted environment.

See [SECURITY.md](SECURITY.md) and [MAKEFILE.md](MAKEFILE.md) for security controls and command contracts.
