# Security Guide

## 1. Scope and Trust Boundaries

JC IPAM API currently targets a local Docker Compose workflow. The default loopback bindings reduce accidental exposure, but they are not authentication, authorization, TLS, or a boundary against a compromised host.

```mermaid
flowchart LR
    Client["Local API client"] -->|HTTP on loopback| API["FastAPI"]
    API --> Validation["Pydantic validation"]
    Validation --> Service["Domain services"]
    Service --> DB[("PostgreSQL")]
    Env[".env / environment"] --> API
    Host["Docker host"] -. trust boundary .- API
```

## 2. Implemented Controls

| Area | Control |
| --- | --- |
| Input | Pydantic schemas strip whitespace on applicable string fields, forbid unknown fields, and validate enums, UUIDs, CIDR, IP family, and pagination |
| Integrity | PostgreSQL primary keys, unique constraints, foreign key restriction, host-only check, CIDR mask check, and GiST overlap exclusion |
| Queries | SQLAlchemy expressions and bound parameters; no request-string SQL concatenation |
| Transactions | Service-level commit/rollback boundaries; row locks for state-sensitive subnet operations |
| Errors | Central handlers return structured, sanitized envelopes for domain, validation, database, and unexpected failures |
| HTTP headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, and `Referrer-Policy: no-referrer` |
| Secrets | Environment-based settings; password uses Pydantic `SecretStr` in application settings |
| Container | Multi-stage image, dedicated non-root UID/GID 10001, dropped capabilities, and `no-new-privileges` |
| Network | API and PostgreSQL published ports bind to `127.0.0.1` by default |
| CI | GitHub Actions permission is `contents: read`; runtime controls and `pip check` are verified in the container job |

## 3. Application Validation and Integrity

Requests reject extra fields and invalid values. CIDRs must be strict networks; addresses must be host addresses in the same family and subnet. IPv4 network/broadcast addresses are not usable for prefixes up to `/30`, and scoped IPv6 addresses are rejected.

The database remains the final integrity boundary. Exact addresses and CIDRs are unique; overlapping CIDRs are excluded; an IP row references a subnet with `ON DELETE RESTRICT`; and stored IPs must be `/32` IPv4 or `/128` IPv6. These controls protect consistency, not authorization.

State policies also protect allocation integrity: deprecated subnets reject new IPs, reserved subnets accept only reserved IPs, allocated IPs prevent a subnet from becoming reserved, and non-empty subnets cannot be deleted.

## 4. Error Sanitization and Headers

Errors use a stable envelope:

```json
{"error":{"code":"SERVICE_UNAVAILABLE","message":"Database unavailable","details":[]}}
```

Domain errors expose an application code and generic message; validation errors expose field/type details required to correct the request. SQLAlchemy failures caused by operational database unavailability return `503`; non-operational SQLAlchemy failures return generic `500` responses, as do unexpected application exceptions. Neither response includes database credentials, SQL text, stack traces, or connection strings.

Every application response passes through security-header middleware or the common error response builder. These headers are baseline hardening, not a complete browser security policy.

## 5. Credentials and Configuration

`.env.example` contains local-development defaults only. `.env` is loaded locally and must remain private and uncommitted; replace these defaults before any shared or protected use. `make setup` refuses to overwrite an existing `.env`, applies restrictive file permissions, and does not print its contents. `SecretStr` masks the password in settings representations; it does not encrypt the file or the environment.

For a protected environment, use dedicated credentials, secret management, rotation, least-privilege database roles, restricted configuration access, and TLS termination. Do not place secrets in Make arguments, backup filenames, logs, issue reports, or generated artifacts.

The Makefile rejects single quotes in user-controlled variables and validates UUIDs, pagination, JSON body files, documentation paths, retry values, and backup paths. These guards reduce shell-quoting and path mistakes but do not make arbitrary untrusted Makefile invocation safe. Treat `COMPOSE`, `PYTHON`, paths, and Docker access as trusted inputs.

## 6. Container and Runtime Verification

The runtime image creates `appuser` with UID/GID 10001 and runs as that user. Compose drops all Linux capabilities and enables `no-new-privileges` for the API service.

```bash
docker compose exec -T api id -u
docker compose exec -T api grep CapEff /proc/1/status
docker compose exec -T api grep NoNewPrivs /proc/1/status
```

Expected CI-verified values are:

```text
10001
CapEff: 0000000000000000
NoNewPrivs: 1
```

The CI workflow explicitly checks these conditions. The PostgreSQL service is a separate container and has its own runtime configuration; do not infer application-container controls for the host or database service.

## 7. Network Exposure

The API is published as `127.0.0.1:${API_PORT:-8001}:8001`; PostgreSQL is published as `127.0.0.1:${POSTGRES_PORT}:5432`; the test database is `127.0.0.1:5434:5432`. The API uses the internal Compose hostname `postgres` and port `5432`.

Loopback binding is not a substitute for firewalling, segmentation, authentication, or TLS. Do not publish these services directly to an untrusted network.

## 8. CI and Evidence

The historical baseline from 2026-12-24 records 2/2 approved jobs—Python Quality and Tests, and Container Build and Smoke Tests—with 120 tests, 635/635 statements, and 86/86 branches. It is tied to commit [`8bda5c146804766cd0b2e4eec6e808be9c8bbfb4`](https://github.com/jacivaldocarvalho/jc-ipam-api/commit/8bda5c146804766cd0b2e4eec6e808be9c8bbfb4) and [workflow run 51677422277](https://github.com/jacivaldocarvalho/jc-ipam-api/actions/runs/51677422277); no new execution is claimed. The quality job enforces these thresholds through `make check`. The container job validates Compose, migrations, HTTP smoke endpoints, runtime UID, capabilities, privilege restriction, and dependency consistency.

These are automated repository checks, not a penetration test, threat-model sign-off, formal certification, or guarantee of security in another deployment environment.

## 9. Residual Risks and Limitations

- Authentication, authorization, tenant isolation, rate limiting, and audit identity are absent.
- TLS, security event aggregation, centralized logs, metrics, and tracing are absent.
- Dependency/version checks do not replace vulnerability scanning, SBOM generation, signed images, or provenance verification.
- Local credentials are plaintext configuration unless the operator provides a secret mechanism.
- Backups may contain sensitive address information. Backup creation is validated by implementation/tests, but a full restore drill is not validated.
- The controlled PostgreSQL failure evidence showed liveness 200, readiness 503, and recovery without an API restart; it does not demonstrate HA or failover.
- CI log capture before cleanup is implemented, but a complete failure-path experiment has not been performed.

See [OPERATIONS.md](OPERATIONS.md) for operational handling and [MAKEFILE.md](MAKEFILE.md) for command safety.
