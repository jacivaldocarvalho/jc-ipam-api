# API Reference

## 1. Overview

JC IPAM API manages IPv4/IPv6 subnets and host addresses through a versioned JSON REST API.

| Property | Value |
| --- | --- |
| Application version | `0.1.0` |
| API prefix | `/api/v1` |
| Default base URL | `http://127.0.0.1:8001` |
| Format | JSON |
| Identifiers | UUID |
| Authentication | Not implemented |

The generated contracts are available at `/docs`, `/redoc`, and `/openapi.json` while the service is running. This reference documents the implemented behavior, not a production deployment promise.

## 2. Operation Summary

There are 13 operations: 2 system, 6 subnet, and 5 IP-address operations.

| Method | Path | Success |
| --- | --- | --- |
| GET | `/health` | 200 |
| GET | `/ready` | 200 |
| POST | `/api/v1/subnets` | 201 |
| GET | `/api/v1/subnets` | 200 |
| GET | `/api/v1/subnets/{subnet_id}` | 200 |
| GET | `/api/v1/subnets/{subnet_id}/utilization` | 200 |
| PATCH | `/api/v1/subnets/{subnet_id}` | 200 |
| DELETE | `/api/v1/subnets/{subnet_id}` | 204 |
| POST | `/api/v1/ip-addresses` | 201 |
| GET | `/api/v1/ip-addresses` | 200 |
| GET | `/api/v1/ip-addresses/{address_id}` | 200 |
| PATCH | `/api/v1/ip-addresses/{address_id}` | 200 |
| DELETE | `/api/v1/ip-addresses/{address_id}` | 204 |

## 3. Schemas

### Subnet

| Field | Type | Create | Update | Description |
| --- | --- | --- | --- | --- |
| `id` | UUID | response | immutable | Server-generated identifier |
| `name` | string, 1–255 | required | mutable | Subnet name |
| `cidr` | IPv4/IPv6 CIDR | required | immutable | Strict network, no host bits |
| `description` | string or null | optional | mutable | Free-form description |
| `location` | string or null, max 255 | optional | mutable | Location metadata |
| `status` | enum | optional | mutable | Defaults to `active` |
| `created_at`, `updated_at` | UTC datetime | response | immutable | Server timestamps |

Subnet status values: `active`, `reserved`, `deprecated`.

### IP address

| Field | Type | Create | Update | Description |
| --- | --- | --- | --- | --- |
| `id` | UUID | response | immutable | Server-generated identifier |
| `subnet_id` | UUID | required | immutable | Parent subnet |
| `address` | IPv4/IPv6 host | required | immutable | Must be usable and inside the subnet |
| `hostname` | string or null, max 255 | optional | mutable | Optional label |
| `description` | string or null | optional | mutable | Free-form description |
| `status` | enum | optional | mutable | Defaults to `allocated` |
| `created_at`, `updated_at` | UTC datetime | response | immutable | Server timestamps |

IP status values: `allocated`, `reserved`.

Applicable string fields strip surrounding whitespace and request schemas reject unknown fields. PATCH requires at least one supported field. Identifiers, CIDRs, addresses, and relationships are immutable after creation. Response timestamps are timezone-aware UTC values; requests do not accept timestamp fields in these contracts.

### Utilization

| Field | JSON type | Meaning |
| --- | --- | --- |
| `subnet_id` | UUID | Target subnet |
| `total_addresses` | string | Total CIDR capacity |
| `usable_addresses` | string | Capacity after the IPv4 rule, if applicable |
| `allocated_addresses` | string | Count of `allocated` child IPs |
| `reserved_addresses` | string | Count of `reserved` child IPs |
| `available_addresses` | string | Usable minus allocated minus reserved |
| `utilization_percentage` | number | Percentage, rounded to three decimal places |

Address counters are decimal strings so IPv6 capacities such as `18446744073709551616` remain exact in JSON clients. The percentage is a numeric JSON value between 0 and 100.

## 4. Query Parameters, Filtering, and Pagination

Subnet listing supports:

| Parameter | Type | Default | Rules |
| --- | --- | --- | --- |
| `ip_version` | string | none | Only `4` or `6` |
| `status` | enum | none | `active`, `reserved`, or `deprecated` |
| `limit` | integer | 20 | 1–100 |
| `offset` | integer | 0 | 0 or greater |

IP listing supports:

| Parameter | Type | Default | Rules |
| --- | --- | --- | --- |
| `subnet_id` | UUID | none | Exact parent match |
| `status` | enum | none | `allocated` or `reserved` |
| `limit` | integer | 20 | 1–100 |
| `offset` | integer | 0 | 0 or greater |

Filters are combined with logical AND. Results are ordered by `created_at ASC, id ASC`. Responses use this envelope:

```json
{"items": [], "total": 0, "limit": 20, "offset": 0}
```

The item query and count query are separate; concurrent changes can therefore make a page and its `total` reflect different moments.

## 5. System Operations

### `GET /health`

Administrative liveness only. It does not query PostgreSQL or test network reachability.

```bash
curl -i http://127.0.0.1:8001/health
```

```json
{"status":"ok"}
```

### `GET /ready`

Administrative database readiness. It executes `SELECT 1`; database failure returns `503`.

```bash
curl -i http://127.0.0.1:8001/ready
```

```json
{"status":"ready","database":"connected"}
```

Neither endpoint proves that an address is reachable through the real network.

## 6. Subnet Operations

### Create

```bash
curl -i -X POST http://127.0.0.1:8001/api/v1/subnets \
  -H 'Content-Type: application/json' \
  -d '{"name":"Core IPv4","cidr":"192.0.2.0/24","description":"Documentation network","location":"DC-BEL-01","status":"active"}'
```

Returns `201` and a `SubnetRead` object. A CIDR must be a strict network; overlapping or duplicate CIDRs are rejected.

IPv6 example:

```bash
curl -i -X POST http://127.0.0.1:8001/api/v1/subnets \
  -H 'Content-Type: application/json' \
  -d '{"name":"Core IPv6","cidr":"2001:db8:100::/64","status":"active"}'
```

### List, retrieve, update, and delete

```bash
curl 'http://127.0.0.1:8001/api/v1/subnets?ip_version=4&status=active&limit=20&offset=0'
curl http://127.0.0.1:8001/api/v1/subnets/SUBNET_UUID
curl -X PATCH http://127.0.0.1:8001/api/v1/subnets/SUBNET_UUID \
  -H 'Content-Type: application/json' -d '{"description":"Updated description","status":"active"}'
curl -i -X DELETE http://127.0.0.1:8001/api/v1/subnets/SUBNET_UUID
```

Update and delete use `200` and `204`. Delete succeeds only for an empty subnet; a subnet containing IPs returns a conflict.

### Utilization

```bash
curl http://127.0.0.1:8001/api/v1/subnets/SUBNET_UUID/utilization
```

Capacity derives from the prefix mathematically. IPv4 networks up to `/30` exclude network and broadcast addresses from usable capacity; IPv6 does not use that subtraction. The service does not enumerate addresses.

## 7. IP-Address Operations

### Create, list, retrieve, update, and delete

```bash
curl -i -X POST http://127.0.0.1:8001/api/v1/ip-addresses \
  -H 'Content-Type: application/json' \
  -d '{"subnet_id":"SUBNET_UUID","address":"192.0.2.10","hostname":"core-01","description":"Core loopback","status":"allocated"}'
curl 'http://127.0.0.1:8001/api/v1/ip-addresses?subnet_id=SUBNET_UUID&status=allocated&limit=20&offset=0'
curl http://127.0.0.1:8001/api/v1/ip-addresses/IP_UUID
curl -X PATCH http://127.0.0.1:8001/api/v1/ip-addresses/IP_UUID \
  -H 'Content-Type: application/json' -d '{"hostname":"core-01-renamed","status":"reserved"}'
curl -i -X DELETE http://127.0.0.1:8001/api/v1/ip-addresses/IP_UUID
```

Creation returns `201`; list, retrieve, and update return `200`; deletion returns `204` with no body. Replace placeholders with UUIDs returned by the API.

An address must use the same family as its subnet, belong to that subnet, and be usable. IPv4 network/broadcast addresses are rejected for prefixes up to `/30`; scoped IPv6 addresses are rejected. Duplicate addresses are conflicts.

## 8. State Policies and Immutability

- `deprecated` subnets reject new IP creation.
- `reserved` subnets accept only `reserved` IPs.
- A subnet with allocated IPs cannot become `reserved`.
- Changing an IP to `allocated` requires an `active` subnet.
- A subnet must be empty before deletion.
- PATCH can change only `name`, `description`, `location`, and `status` for subnets; `hostname`, `description`, and `status` for IPs.

## 9. HTTP Statuses and Error Envelope

| Status | Meaning |
| --- | --- |
| 200 | Successful read, update, utilization, or health/readiness |
| 201 | Resource created |
| 204 | Resource deleted; empty body |
| 404 | Resource not found |
| 409 | Conflict with uniqueness, overlap, or non-empty deletion |
| 422 | Request or domain validation failure |
| 500 | Non-operational SQLAlchemy error or unexpected application exception |
| 503 | Operational database unavailability handled by the service |

The standard envelope is:

```json
{
  "error": {
    "code": "SUBNET_CIDR_OVERLAP",
    "message": "Resource conflict",
    "details": []
  }
}
```

Validation errors may include details:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [{"field":"body.cidr","message":"Invalid request value","type":"value_error"}]
  }
}
```

### Real domain error codes

| Code | HTTP | Condition |
| --- | --- | --- |
| `SUBNET_CIDR_CONFLICT` | 409 | Exact CIDR already exists |
| `SUBNET_CIDR_OVERLAP` | 409 | CIDR overlaps another subnet |
| `SUBNET_NOT_FOUND` | 404 | Subnet UUID does not exist |
| `SUBNET_NOT_EMPTY` | 409 | Delete requested for a subnet with IPs |
| `SUBNET_DEPRECATED` | 422 | New IP requested in deprecated subnet |
| `SUBNET_RESERVED_POLICY` | 422 | Non-reserved IP requested in reserved subnet |
| `SUBNET_ALLOCATION_CONFLICT` | 422 | Reserved transition conflicts with allocated IPs |
| `SUBNET_ALLOCATION_INVALID` | 422 | Allocation requires an active subnet |
| `SUBNET_OCCUPANCY_INVALID` | 422 | Stored occupancy would make availability negative |
| `IP_ADDRESS_CONFLICT` | 409 | Exact IP address already exists |
| `IP_ADDRESS_NOT_FOUND` | 404 | IP UUID does not exist |
| `IP_ADDRESS_INVALID` | 422 | Address is not usable in the subnet |
| `UPDATE_FIELDS_REQUIRED` | 422 | PATCH body contains no fields |
| `VALIDATION_ERROR` | 422 | Schema validation failed |
| `SERVICE_UNAVAILABLE` | 503 | Operational database unavailability handled by the service |

Generic `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `INTERNAL_SERVER_ERROR`, and `HTTP_ERROR` codes can also be emitted by the common HTTP handlers for corresponding framework or unexpected failures. SQLAlchemy errors that are not operational database-unavailability failures, and unexpected application exceptions, return HTTP `500`.

## 10. Limitations

The API has no authentication or authorization, does not configure or monitor network devices, does not test reachability, and has no high-availability, load benchmark, or production deployment guarantee. Pagination count and item reads are not a repeatable snapshot under concurrent modifications. See the [architecture document](ARCHITECTURE.md) for persistence and transaction details.
