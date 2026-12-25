# Makefile Target Contract

## 1. Scope

The Makefile is the preferred local entry point for JC IPAM API setup, Compose lifecycle, API checks, CRUD examples, backups, testing, and quality gates. `make help` exposes 39 user-facing command entries, including the `migrations`/`migrate` alias. The `.PHONY` declaration contains 48 targets total; this includes aliases, CRUD targets, lifecycle/quality commands, and internal validation or prerequisite helpers.

All commands run from the repository root. A failing prerequisite, invalid parameter, failed HTTP status, migration error, test failure, or coverage failure returns non-zero.

## 2. Defaults and Safety

| Variable | Default |
| --- | --- |
| `COMPOSE` | `docker compose` |
| `COMPOSE_PROJECT` | `jc-ipam-api` |
| `TEST_PROJECT` | `jc-ipam-test` (must remain exact) |
| `BASE_URL` | `http://127.0.0.1:8001` |
| `HOST` / `PORT` | `127.0.0.1` / `8001` |
| `VERSION` | `0.1.0` |
| `LIMIT` / `OFFSET` | `20` / `0` |
| `CURL_TIMEOUT` | `10` seconds |
| `READY_ATTEMPTS` / `READY_INTERVAL` | `30` / `2` seconds |
| `LOG_TAIL` / `FOLLOW` | `100` / `0` |
| `DOC_PATH` | empty; defaults to `/docs` |
| `BODY_FILE` / `RESOURCE_ID` | empty; required by write/read targets |
| `BACKUP_DIR` | `backups` |
| `VENV` / `PYTHON` | `.venv` / `.venv/bin/python` |
| `TEST_DB_HOST` / `TEST_DB_PORT` | `127.0.0.1` / `5434` |
| `TEST_DB_NAME` / `TEST_DB_USER` / `TEST_DB_PASSWORD` | `jc_ipam_test` / `jc_ipam_test` / `jc_ipam_test` |

The Makefile rejects single quotes in user-provided variables. It validates UUIDs, JSON body files, pagination, retry values, documentation paths, test database identity, and backup path components. `setup` refuses to overwrite `.env`; `down` preserves the main volume; `backup` refuses overwrites and unsafe paths. Treat custom `COMPOSE`, `PYTHON`, paths, and Docker access as trusted.

## 3. Lifecycle and Diagnostics Targets

| Target | Use and behavior | Example |
| --- | --- | --- |
| `help` | Show available documented targets; no state change | `make help` |
| `setup` | Copy `.env.example` to `.env` only if absent; mode 600 | `make setup` |
| `build` | Build the `api` image | `make build` |
| `up` | Run migrations, then start the main stack with bounded waits | `make up` |
| `down` | Stop main services and preserve volumes | `make down` |
| `restart` | Restart `api`, then wait for readiness | `make restart` |
| `status` | Show main Compose status | `make status` |
| `logs` | Show logs; `FOLLOW=1` follows them; `LOG_TAIL` controls lines | `make logs FOLLOW=1 LOG_TAIL=200` |
| `dev` | Run Uvicorn reload server using `HOST`, `PORT`, and `PYTHON` | `make dev PORT=8001` |
| `migrations` / `migrate` | Apply Alembic migrations through a one-off API container | `make migrations` |
| `backup` | Create a private, non-overwriting custom-format PostgreSQL dump | `make backup BACKUP_DIR=backups` |
| `count` | Count `subnets` and `ip_addresses` in PostgreSQL | `make count` |

`up` uses the configured Compose project; the API connects internally to `postgres:5432`. `down` is not volume-destructive. `backup` creates mode-700 directory/mode-600 file output and validates symlinks and containment.

## 4. API Check and CRUD Targets

| Target | Use and parameters | Example |
| --- | --- | --- |
| `api-tools` | Internal prerequisite: require `curl` and `jq` | `make api-tools` |
| `health` | Check `/health` for `status=ok` | `make health BASE_URL=http://127.0.0.1:8001` |
| `ready` | Check `/ready` for connected database | `make ready` |
| `wait-ready` | Retry readiness with `READY_ATTEMPTS`, `READY_INTERVAL`, `CURL_TIMEOUT` | `make wait-ready READY_ATTEMPTS=60` |
| `docs` | Check only `/docs`, `/redoc`, or `/openapi.json` via `DOC_PATH` | `make docs DOC_PATH=/openapi.json` |
| `subnet-list` | List subnets with `LIMIT` and `OFFSET` | `make subnet-list LIMIT=20 OFFSET=0` |
| `subnet-get` | Get subnet by canonical `RESOURCE_ID` | `make subnet-get RESOURCE_ID=00000000-0000-4000-8000-000000000001` |
| `subnet-create` | POST JSON object from `BODY_FILE` | `make subnet-create BODY_FILE=subnet.json` |
| `subnet-update` | PATCH subnet from `BODY_FILE` and `RESOURCE_ID` | `make subnet-update RESOURCE_ID=00000000-0000-4000-8000-000000000001 BODY_FILE=patch.json` |
| `subnet-delete` | Delete subnet by `RESOURCE_ID` | `make subnet-delete RESOURCE_ID=00000000-0000-4000-8000-000000000001` |
| `ip-list` | List IP addresses with `LIMIT` and `OFFSET` | `make ip-list LIMIT=20` |
| `ip-get` | Get IP address by canonical `RESOURCE_ID` | `make ip-get RESOURCE_ID=00000000-0000-4000-8000-000000000002` |
| `ip-create` | POST JSON object from `BODY_FILE` | `make ip-create BODY_FILE=ip.json` |
| `ip-update` | PATCH IP address from `BODY_FILE` and `RESOURCE_ID` | `make ip-update RESOURCE_ID=00000000-0000-4000-8000-000000000002 BODY_FILE=patch.json` |
| `ip-delete` | Delete IP address by `RESOURCE_ID` | `make ip-delete RESOURCE_ID=00000000-0000-4000-8000-000000000002` |
| `utilization` | Query subnet utilization by `RESOURCE_ID` | `make utilization RESOURCE_ID=00000000-0000-4000-8000-000000000001` |

These targets use bounded `curl --fail-with-body --silent --show-error`, validate prerequisites, and use `jq` to check expected response shapes. CRUD list targets expose only `limit` and `offset`; use `curl` directly for API filters such as `ip_version`, `status`, or `subnet_id`.

## 5. Helper and Validation Targets

| Target | Contract |
| --- | --- |
| `pagination` | Fails unless `1 <= LIMIT <= 100` and `OFFSET >= 0` |
| `uuid` | Fails unless `RESOURCE_ID` is a canonical UUID |
| `body-file` | Requires an existing `BODY_FILE` containing a JSON object |
| `require-python` | Requires executable `PYTHON` (default `.venv/bin/python`) |
| `test-env` | Prints the fixed isolated test database endpoint/name, not application secrets |
| `test-db-validate` | Verifies the connected test database identity is `jc_ipam_test` / `jc_ipam_test` |

These helpers are public `.PHONY` targets because other commands invoke them directly. Invalid values fail before requests or migrations execute.

## 6. Quality and Test Targets

| Target | Behavior | Example |
| --- | --- | --- |
| `lint` | Run Ruff lint checks | `make lint` |
| `format` | Format Python sources with Ruff | `make format` |
| `format-check` | Verify Ruff formatting without changing files | `make format-check` |
| `pip-check` | Verify installed dependency consistency | `make pip-check` |
| `test-up` | Start only isolated `postgres-test` | `make test-up` |
| `test-down` | Stop only isolated test project | `make test-down` |
| `test-migrate` | Validate identity and apply Alembic to test DB | `make test-migrate` |
| `drift` | Run Alembic drift check against test DB | `make drift` |
| `test-unit` | Run unit tests with warnings as errors | `make test-unit` |
| `test-integration` | Start/migrate isolated DB and run integration tests | `make test-integration` |
| `test` | Start/migrate DB and require at least 120 passed tests and no skips | `make test` |
| `coverage` | Run tests with 100% statement and branch requirements | `make coverage` |
| `check` | Full gate: test DB, drift, lint, formatting, pip, tests, coverage, cleanup | `make check` |
| `clean` | Remove generated quality artifacts only; preserve `.env`, `.venv`, backups, volumes | `make clean` |

Historical baseline evidence from 2026-12-24 is 120 tests, 635/635 statements, and 86/86 branches, tied to commit [`8bda5c146804766cd0b2e4eec6e808be9c8bbfb4`](https://github.com/jacivaldocarvalho/jc-ipam-api/commit/8bda5c146804766cd0b2e4eec6e808be9c8bbfb4) and [CI run 51677422277](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/runs/51677422277). No new execution is claimed. `check` captures test output and prints test-database logs before cleanup when it fails. That failure-log path is implemented, but it has not been validated through a complete experimental failure run.

## 7. Recommended Workflows

Fresh local stack:

```bash
make setup build up
make health ready docs
```

API CRUD with temporary JSON files:

```bash
make subnet-create BODY_FILE=/path/to/subnet.json
make subnet-list LIMIT=20 OFFSET=0
make ip-create BODY_FILE=/path/to/ip.json
make utilization RESOURCE_ID=00000000-0000-4000-8000-000000000001
```

Quality gate:

```bash
make check
```

The CI workflow uses this gate in its Python Quality and Tests job and has two approved jobs overall: quality/tests and container build/smoke tests.
