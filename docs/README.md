# JC IPAM API Documentation

## Overview

This documentation set describes the implemented architecture, HTTP contracts, operational procedures, security controls, Makefile commands, and documented change history of JC IPAM API.

The documents are written for the current implementation and its local Docker Compose workflow. They do not claim production readiness and do not describe unimplemented capabilities.

## Documentation Index

| Document | Purpose |
| --- | --- |
| [Project README](../README.md) | Project overview, network/telecommunications motivation, quickstart, stack, configuration, API summary, examples, quality evidence, limitations, author, and MIT license |
| [Software Architecture](ARCHITECTURE.md) | Layer responsibilities, data model, PostgreSQL types and constraints, transactions, locks, concurrency, states, capacity calculations, and architectural limits |
| [API Reference](API.md) | The 13 REST operations, schemas, parameters, filters, pagination, ordering, status codes, error envelopes, state policies, and reproducible `curl` examples |
| [Operations Guide](OPERATIONS.md) | Setup, migrations, container lifecycle, health/readiness, diagnostics, backup handling, recovery behavior, test isolation, and CI |
| [Security Guide](SECURITY.md) | Validation, database integrity, sanitized errors, response headers, credential handling, container restrictions, network exposure, evidence, and residual risks |
| [Makefile Target Contract](MAKEFILE.md) | Public targets, aliases, parameters, safety checks, CRUD helpers, testing commands, quality gates, and usage examples |
| [Changelog](CHANGELOG.md) | Evidence-based history of implemented functionality using Keep a Changelog structure |

## Recommended Reading by Profile

### Application and backend developers

1. [Project README](../README.md) for the system context and quickstart.
2. [Makefile Target Contract](MAKEFILE.md) for reproducible local commands.
3. [Software Architecture](ARCHITECTURE.md) for module and persistence boundaries.
4. [API Reference](API.md) for integration contracts and state rules.
5. [Security Guide](SECURITY.md) for implemented controls and limitations.

### Network and telecommunications engineers

1. [Project README](../README.md) for IPAM motivation and IPv4/IPv6 scope.
2. [API Reference](API.md) for subnet, address, utilization, and allocation behavior.
3. [Operations Guide](OPERATIONS.md) for health interpretation and service procedures.
4. [Software Architecture](ARCHITECTURE.md) for CIDR/INET persistence and capacity calculation.

### DevOps and SRE engineers

1. [Project README](../README.md) for the stack and quickstart.
2. [Operations Guide](OPERATIONS.md) for lifecycle, diagnostics, backup, recovery, isolation, and CI.
3. [Makefile Target Contract](MAKEFILE.md) for bounded commands and quality workflows.
4. [Security Guide](SECURITY.md) for container and configuration controls.
5. [Software Architecture](ARCHITECTURE.md) for transactions, locks, and readiness boundaries.

### Technical reviewers and maintainers

1. [Changelog](CHANGELOG.md) for the consolidated implemented baseline.
2. [Software Architecture](ARCHITECTURE.md) for design decisions and limits.
3. [API Reference](API.md) for externally visible behavior.
4. [Security Guide](SECURITY.md) and [Operations Guide](OPERATIONS.md) for controls and evidence.

## Documentation Principles

- English-language technical documentation.
- Relative links between repository documents.
- Commands and claims grounded in the current code, tests, Compose files, Dockerfile, CI workflow, and Git history.
- Explicit distinction between administrative API availability and real network availability.
- Explicit limitations rather than assumptions about deployment environments.

## Project Information

| Property | Value |
| --- | --- |
| Project | JC IPAM API |
| API prefix | `/api/v1` |
| Application version | `0.1.0` |
| License | MIT |
| Author | Jacivaldo Carvalho |

[Back to project README](../README.md)
