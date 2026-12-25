# Changelog

All notable implemented changes to JC IPAM API are consolidated below.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and version terminology follows [Semantic Versioning](https://semver.org/). `Unreleased` is intentionally empty; the initial implementation is consolidated under version `0.1.0` below.

## [Unreleased]

## [0.1.0] - 2026-12-24

### Added

- Added a FastAPI application foundation with configurable settings, a versioned `/api/v1` router, OpenAPI, Swagger UI, and ReDoc endpoints.
- Added subnet management for strict IPv4 and IPv6 CIDRs with create, list, retrieve, update, utilization, and delete operations.
- Added IP-address management for IPv4 and IPv6 host addresses with create, list, retrieve, update, and delete operations.
- Added subnet states `active`, `reserved`, and `deprecated`, and IP-address states `allocated` and `reserved`.
- Added filtering by subnet IP version/status and IP subnet/status, deterministic pagination, and utilization reporting.
- Added standardized JSON error envelopes with structured validation details.
- Added administrative `/health` liveness and database-backed `/ready` readiness endpoints.
- Added Alembic migration support and a PostgreSQL 17 Docker Compose environment, including an isolated test database.
- Added Docker image construction and a GitHub Actions workflow with quality/tests and container build/smoke-test jobs.
- Added architecture, API, operations, security, Makefile, and documentation-index material.

### Changed

- Added layered API, schema, service, repository, model, and database boundaries.
- Added PostgreSQL-native `CIDR` and `INET` persistence with UUID identifiers, timezone-aware timestamps, and enum state columns.
- Added database-level uniqueness for CIDRs and IP addresses, a GiST exclusion constraint for overlapping subnets, a host-only address check, a foreign key with restrictive deletion, and an IP subnet index.
- Added service-level transaction commit/rollback handling and row locks for state-sensitive subnet operations.
- Added non-enumerating IPv4/IPv6 capacity calculations, including IPv4 network/broadcast usability rules and exact decimal-string counters for large capacities.
- Added strict request validation, immutable identity/network fields, state-dependent allocation policies, and conflict mapping for database integrity violations.
- Added standardized response security headers: `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy`.
- Added environment-based configuration with masked password representation and local loopback port bindings.
- Added Makefile workflows for setup, lifecycle, migrations, health/readiness, API CRUD checks, utilization, backups, isolated tests, quality checks, and cleanup.
- Added bounded retries, input checks, non-overwriting backup handling, test database identity validation, and preservation of the main database volume during normal teardown.

### Fixed

- Fixed double-counting of reserved addresses in utilization accounting.
- Corrected utilization aggregation using independent PostgreSQL `COUNT(...) FILTER (WHERE ...)` expressions for allocated and reserved addresses.
- Added six PostgreSQL-backed HTTP regression cases covering empty, allocated-only, reserved-only, mixed, fully occupied IPv4, and mixed IPv6 subnets.

### Security

- Added non-root application-container execution with UID/GID 10001.
- Added dropped Linux capabilities and `no-new-privileges` configuration for the API service.
- Added CI verification for UID 10001, `CapEff` zero, and `NoNewPrivs` enabled.
- Added request validation, parameterized SQLAlchemy persistence, database constraints, transaction rollback, and sanitized generic handling for database/unexpected errors.
- Added local-only default publication for API, PostgreSQL, and test PostgreSQL ports.
- Added read-only GitHub Actions contents permission and dependency consistency checks.

### Testing

- Added unit and integration test coverage for schemas, validators, models, repositories, services, endpoints, migrations, readiness, and API behavior.
- Added concurrency tests for conflicting subnet creation and state-sensitive operations.
- Added the enforced baseline of 120 passing tests with no skips through the Makefile contract.
- Added enforcement of 100% statement coverage and 100% branch coverage.
- Added CI checks for linting, formatting, dependency consistency, migration drift, HTTP smoke behavior, and container runtime controls.
- Local release-candidate evidence: 126 tests passed, including 89 unit tests and 37 integration tests, with zero skips.
- Local coverage evidence: 635/635 statements and 86/86 branches covered.
- Release-candidate CI passed both quality and container jobs at commit `92b9c85` ([workflow run](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/runs/51700673981)).

### Infrastructure

- Added multi-stage Docker image construction on Python 3.12 slim.
- Added Compose health checks, PostgreSQL dependency ordering, migration execution before API startup, and a persistent `postgres_data` volume.
- Added a separate `compose.test.yaml` stack using PostgreSQL 17, port `5434`, and temporary storage for integration tests.
- Added CI cleanup and failure-path test database log capture behavior.

### Documentation

- Added English documentation for architecture, API contracts, operations, security, Makefile usage, project navigation, and the implemented change baseline.
- Documented the distinction between administrative liveness/readiness and actual network reachability.
- Documented limitations including absent authentication/authorization, TLS, rate limiting, network-device configuration, high availability, load benchmarking, and production deployment automation.

## Known Limitations

- Authentication, authorization, tenant isolation, rate limiting, and audit identity are not implemented.
- TLS, centralized log aggregation, metrics, tracing, automated vulnerability scanning, and signed/provenance-verified images are not implemented.
- Backup creation and path-safety behavior are implemented, but a complete backup restoration drill is not validated.
- The controlled PostgreSQL interruption evidence demonstrates liveness 200, readiness 503, and recovery without an API restart; it does not demonstrate high availability or failover.
- CI failure-path log capture before cleanup is implemented, but a complete experimental failure run has not been validated.
- The API does not configure devices, discover equipment, test address reachability, or prove real network availability.

[Documentation Index](README.md) |
[Project README](../README.md) |
[MIT License](../LICENSE)
