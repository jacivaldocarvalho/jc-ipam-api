# JC IPAM API

REST API for IPv4 and IPv6 address management, subnet allocation, reservation, conflict prevention, and network capacity tracking.

[![CI](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/workflows/ci.yaml/badge.svg?branch=main)](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/workflows/ci.yaml) ![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white) ![Docker](https://img.shields.io/badge/Docker%20Compose-enabled-2496ED?logo=docker&logoColor=white) [![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## Overview

JC IPAM API is a modular backend for keeping address plans and allocations consistent across network and telecommunications operations. It stores strict IPv4 and IPv6 subnets, host addresses, reservation state, descriptive metadata, and utilization data behind a versioned REST API.

This repository is an implementation and engineering reference. It does not claim production readiness, and it does not directly configure routers, switches, firewalls, or other network equipment.

## Motivation

NOC, ISP, data-center, enterprise, and telecom teams need a shared source of truth for address space. Clear subnet boundaries and unique host addresses reduce duplicate allocations, make capacity planning auditable, and give automation a stable contract for future provisioning workflows.

The project applies network engineering, backend, DevOps, and SRE practices to a focused IP address management service. Integration with the broader JC NetOps Suite is a future direction, not a current feature.

## Features

- Strict CIDR validation for IPv4 and IPv6 networks.
- IPv4/IPv6 host-address validation and PostgreSQL `INET` persistence.
- Subnet CRUD with active, reserved, and deprecated states.
- IP-address CRUD with allocated and reserved states.
- Duplicate-address prevention and overlapping-subnet prevention at the database layer.
- Subnet utilization totals for total, usable, allocated, reserved, and available addresses.
- Filtering by IP version, subnet status, IP subnet, and IP status.
- Deterministic paginated list contracts with `limit` and `offset`.
- UTC-aware timestamps and standardized JSON errors.
- Health, readiness, OpenAPI, Swagger UI, and ReDoc endpoints.
- Alembic migrations, Docker Compose, Make targets, automated tests, and GitHub Actions CI.

## Architecture

The application is a modular monolith with explicit API, schema, service, repository, model, and database responsibilities.

```mermaid
flowchart LR
    Client["API client / Swagger UI"] --> Router["FastAPI v1 router"]
    Router --> Schema["Pydantic schemas"]
    Schema --> Service["Service layer"]
    Service --> Repository["Repository layer"]
    Repository --> ORM["SQLAlchemy ORM"]
    ORM --> DB[("PostgreSQL 17")]
    Migration["Alembic migrations"] --> DB
```

| Layer | Responsibility |
| --- | --- |
| API | HTTP routing, dependency injection, health, and error handlers |
| Schema | Request validation and response serialization |
| Service | Domain rules, conflict checks, utilization, and transactions |
| Repository | Query and persistence operations |
| Model | SQLAlchemy entities, relationships, enums, and constraints |
| Database | Durable PostgreSQL storage with `CIDR`, `INET`, UUID, and exclusion constraints |
| Migration | Versioned schema changes through Alembic |

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python 3.12+ | Application runtime |
| FastAPI and Uvicorn | REST API and ASGI server |
| Pydantic | Validation and serialization |
| SQLAlchemy and Psycopg | ORM and PostgreSQL driver |
| PostgreSQL 17 | Persistent IPAM data |
| Alembic | Database migrations and drift checks |
| Docker Compose | Local application and database orchestration |
| Pytest and Coverage.py | Unit, integration, and coverage verification |
| Ruff | Linting and formatting |
| GitHub Actions | Two-job continuous integration workflow |

## Quickstart

### Prerequisites

- Git
- Docker Engine and Docker Compose
- GNU Make, `curl`, and `jq`
- Python 3.12+ for local development

```bash
git clone https://github.com/jacivaldocarvalho/jc-ipam-api.git
cd jc-ipam-api
make setup
make build
make up
make health
make ready
```

The default API is available at `http://127.0.0.1:8001`. `make up` applies migrations before starting the API stack. Stop it with `make down`; the PostgreSQL volume is preserved. Use `docker compose down -v` only when removing the local database is intentional.

## Configuration

Configuration is loaded from `.env` through Pydantic Settings. Start from `.env.example`; its credentials are for local development only and must be replaced before any shared or protected use.

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `JC IPAM API` | Application title |
| `APP_VERSION` | `0.1.0` | API version metadata |
| `ENVIRONMENT` | `development` | Runtime environment label |
| `API_V1_PREFIX` | `/api/v1` | Versioned API prefix |
| `API_PORT` | `8001` | Published API port |
| `POSTGRES_HOST` | `127.0.0.1` | Database host outside Compose |
| `POSTGRES_PORT` | `5433` | Database port outside Compose |
| `POSTGRES_DB` | `jc_ipam` | Database name |
| `POSTGRES_USER` | `jc_ipam` | Database user |
| `POSTGRES_PASSWORD` | `jc_ipam_dev` | Database password |

Inside Compose, the API connects to the `postgres` service on port `5432`; the host-facing database port remains `5433`.

## API Reference

Interactive documentation is generated by FastAPI at `/docs`, `/redoc`, and `/openapi.json`.

### Operations

The API exposes 13 REST operations: two system operations, six subnet operations, and five IP-address operations.

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Administrative liveness; returns `{"status":"ok"}` |
| GET | `/ready` | Database readiness; returns `503` when the database cannot be reached |
| POST | `/api/v1/subnets` | Create a strict, non-overlapping subnet |
| GET | `/api/v1/subnets` | List subnets; filters: `ip_version`, `status`, `limit`, `offset` |
| GET | `/api/v1/subnets/{subnet_id}` | Retrieve a subnet |
| GET | `/api/v1/subnets/{subnet_id}/utilization` | Calculate subnet utilization |
| PATCH | `/api/v1/subnets/{subnet_id}` | Update subnet metadata or status |
| DELETE | `/api/v1/subnets/{subnet_id}` | Delete a subnet when referential rules allow |
| POST | `/api/v1/ip-addresses` | Allocate or reserve a unique host address in a subnet |
| GET | `/api/v1/ip-addresses` | List IP addresses; filters: `subnet_id`, `status`, `limit`, `offset` |
| GET | `/api/v1/ip-addresses/{address_id}` | Retrieve an IP address |
| PATCH | `/api/v1/ip-addresses/{address_id}` | Update hostname, description, or status |
| DELETE | `/api/v1/ip-addresses/{address_id}` | Delete an IP address |

Subnet statuses are `active`, `reserved`, and `deprecated`. IP-address statuses are `allocated` and `reserved`. List responses contain `items`, `total`, `limit`, and `offset`.

### Reproducible curl examples

```bash
curl -X POST http://127.0.0.1:8001/api/v1/subnets -H 'Content-Type: application/json' -d '{"name":"Core IPv4","cidr":"192.0.2.0/24","status":"active"}'
curl -X POST http://127.0.0.1:8001/api/v1/subnets -H 'Content-Type: application/json' -d '{"name":"Core IPv6","cidr":"2001:db8:100::/64","status":"active"}'
curl 'http://127.0.0.1:8001/api/v1/subnets?ip_version=4&status=active&limit=20&offset=0'
curl -X POST http://127.0.0.1:8001/api/v1/ip-addresses -H 'Content-Type: application/json' -d '{"subnet_id":"SUBNET_UUID","address":"192.0.2.10","hostname":"core-01","status":"allocated"}'
curl http://127.0.0.1:8001/api/v1/subnets/SUBNET_UUID/utilization
curl http://127.0.0.1:8001/health && curl http://127.0.0.1:8001/ready
```

Replace `SUBNET_UUID` with the UUID returned by the create or list response. Errors use `{"error":{"code":"...","message":"...","details":[]}}`; typical statuses are `201`, `200`, `204`, `404`, `409`, `422`, and `503`.

## Make Commands and Usage

`make help` exposes 39 user-facing command entries, including the `migrations`/`migrate` alias and CRUD commands. The Makefile declares 48 `.PHONY` targets in total, including validation/prerequisite helpers and lifecycle/quality targets. Run `make help` for the command list.

```bash
make setup
make status
make migrations
make subnet-list LIMIT=20 OFFSET=0
make ip-list LIMIT=20 OFFSET=0
make docs DOC_PATH=/openapi.json
make check
```

CRUD commands accept `RESOURCE_ID` for reads, updates, and deletes, and `BODY_FILE` for create and update requests. `make backup` creates a non-overwriting PostgreSQL dump under `BACKUP_DIR`.

## Concurrency and Data Integrity

PostgreSQL transactions and constraints are the final conflict boundary. Subnets cannot overlap through an exclusion constraint, IP addresses are unique, and an IP address must be a host address inside its subnet. Concurrent collisions are returned as conflicts rather than silently creating duplicate allocations. This is transactional integrity, not a load benchmark or capacity guarantee.

## Reliability and Recovery

Administrative availability and actual network availability are different concerns. `/health` confirms only that the application process answers; `/ready` runs `SELECT 1` against PostgreSQL. Successful IPAM responses confirm the API/database path only and do not prove that an allocated address is reachable or that a real network is operational.

```mermaid
sequenceDiagram
    participant Monitor
    participant API
    participant DB as PostgreSQL
    Monitor->>API: GET /health
    API-->>Monitor: 200 process is answering
    Monitor->>API: GET /ready
    API->>DB: SELECT 1
    DB-->>API: connection result
    API-->>Monitor: 200 ready or 503 unavailable
```

Compose health checks use `/health`; operational readiness should use `/ready`. SQLAlchemy connection pre-ping and standardized `503` handling support recovery from transient database loss, not high availability or automated network recovery.

## Quality and Continuous Integration

| Evidence | Result |
| --- | --- |
| Baseline evidence (2026-12-24) | 120 tests; 635/635 statements; 86/86 branches; CI 2/2 jobs |
| Evidence commit | [`8bda5c146804766cd0b2e4eec6e808be9c8bbfb4`](https://github.com/jacivaldocarvalho/jc-ipam-api/commit/8bda5c146804766cd0b2e4eec6e808be9c8bbfb4) |
| CI run | [Workflow run 51677422277](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/runs/51677422277) |
| REST operations | 13 |
| `make help` command entries | 39 |
| `.PHONY` targets | 48, including aliases and helpers |
| CI workflow | 2/2 jobs passed: Python Quality and Tests; Container Build and Smoke Tests |

The baseline CI run above recorded Ruff, dependency checks, migrations and drift validation, tests with statement/branch coverage enforcement, a Docker build, HTTP smoke tests, and container security checks. This document does not claim a new execution.

## Limitations

- No authentication, authorization, or tenant isolation.
- No direct network-device configuration, discovery, monitoring, or reachability testing.
- No high-availability database, load benchmark, or production deployment automation.
- No claim of production readiness; deployment hardening, TLS, secret management, observability, and policy remain environment-specific.
- Integration with the JC NetOps Suite is planned for the future and is not implemented here.

## Documentation

Generated API documentation is available at `/docs`, `/redoc`, and `/openapi.json` while the service is running. The repository documentation set is the current documented baseline.

- [Documentation index](docs/README.md)
- [API Reference](docs/API.md)
- [Software Architecture](docs/ARCHITECTURE.md)
- [Change History](docs/CHANGELOG.md)
- [Makefile Command Reference](docs/MAKEFILE.md)
- [Operations Guide](docs/OPERATIONS.md)
- [Security Guide](docs/SECURITY.md)

## Author

**Jacivaldo Carvalho**

Telecommunications Engineer | DevOps Engineer | SRE | Networking

[GitHub](https://github.com/jacivaldocarvalho) |
[LinkedIn](https://www.linkedin.com/in/jacivaldocarvalho) |
[Website](https://www.jacivaldocarvalho.com/)

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for more information.
