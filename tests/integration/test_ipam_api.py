from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.services import IPAddressService, SubnetService

pytest_plugins = ["tests.integration.test_repositories"]

TEST_PREFIX = "/api/v1"


@pytest.fixture(autouse=True)
def clean_test_database(test_engine):
    with test_engine.begin() as connection:
        assert connection.execute(text("SELECT current_database()")).scalar_one() == (
            "jc_ipam_test"
        )
        assert test_engine.url.host == "127.0.0.1"
        assert test_engine.url.port == 5434
        connection.execute(text("DELETE FROM ip_addresses"))
        connection.execute(text("DELETE FROM subnets"))
    yield
    with test_engine.begin() as connection:
        connection.execute(text("DELETE FROM ip_addresses"))
        connection.execute(text("DELETE FROM subnets"))


@pytest.fixture
def client(test_engine):
    application = create_app()

    def override_get_db():
        with Session(test_engine) as session:
            yield session

    application.dependency_overrides[get_db] = override_get_db
    with TestClient(application) as test_client:
        yield test_client
    application.dependency_overrides.clear()


def subnet(client, cidr="198.51.100.0/29", name="test subnet", status="active"):
    response = client.post(
        f"{TEST_PREFIX}/subnets",
        json={"name": name, "cidr": cidr, "status": status},
    )
    assert response.status_code == 201
    return response.json()


def ip(client, subnet_id, address, status="allocated"):
    response = client.post(
        f"{TEST_PREFIX}/ip-addresses",
        json={"subnet_id": subnet_id, "address": address, "status": status},
    )
    assert response.status_code == 201
    return response.json()


def test_http_crud_ipv4_ipv6_and_filters_pagination(client):
    v4 = subnet(client, name="v4")
    v6 = subnet(client, "2001:db8:100::/126", "v6")
    address = ip(client, v4["id"], "198.51.100.1")
    ip(client, v6["id"], "2001:db8:100::1", "reserved")

    filtered = client.get(f"{TEST_PREFIX}/subnets?ip_version=4")
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["total"] == 1
    assert (
        client.get(f"{TEST_PREFIX}/subnets?status=active&limit=1&offset=1").json()[
            "total"
        ]
        == 2
    )
    listed = client.get(
        f"{TEST_PREFIX}/ip-addresses?subnet_id={v4['id']}&status=allocated&limit=1"
    )
    assert listed.status_code == 200 and listed.json()["total"] == 1
    assert (
        client.patch(
            f"{TEST_PREFIX}/subnets/{v4['id']}", json={"name": "renamed"}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{TEST_PREFIX}/ip-addresses/{address['id']}", json={"hostname": "host"}
        ).status_code
        == 200
    )


def test_utilization_delete_and_restrictive_delete(client):
    created = subnet(client)
    ip(client, created["id"], "198.51.100.1")
    utilization = client.get(f"{TEST_PREFIX}/subnets/{created['id']}/utilization")
    assert utilization.status_code == 200
    assert utilization.json()["allocated_addresses"] == "1"
    assert client.delete(f"{TEST_PREFIX}/subnets/{created['id']}").status_code == 409
    assert (
        client.delete(
            f"{TEST_PREFIX}/ip-addresses/{utilization.json()['subnet_id']}"
        ).status_code
        == 404
    )


@pytest.mark.parametrize(
    ("cidr", "addresses", "expected"),
    [
        (
            "198.51.100.0/29",
            [],
            {
                "total": "8",
                "usable": "6",
                "allocated": "0",
                "reserved": "0",
                "available": "6",
                "percentage": 0.0,
            },
        ),
        (
            "198.51.100.0/29",
            [("198.51.100.1", "allocated"), ("198.51.100.2", "allocated")],
            {
                "total": "8",
                "usable": "6",
                "allocated": "2",
                "reserved": "0",
                "available": "4",
                "percentage": 33.333,
            },
        ),
        (
            "198.51.100.0/29",
            [("198.51.100.1", "reserved"), ("198.51.100.2", "reserved")],
            {
                "total": "8",
                "usable": "6",
                "allocated": "0",
                "reserved": "2",
                "available": "4",
                "percentage": 33.333,
            },
        ),
        (
            "198.51.100.0/29",
            [
                ("198.51.100.1", "allocated"),
                ("198.51.100.2", "reserved"),
                ("198.51.100.3", "allocated"),
            ],
            {
                "total": "8",
                "usable": "6",
                "allocated": "2",
                "reserved": "1",
                "available": "3",
                "percentage": 50.0,
            },
        ),
        (
            "198.51.100.0/30",
            [("198.51.100.1", "allocated"), ("198.51.100.2", "reserved")],
            {
                "total": "4",
                "usable": "2",
                "allocated": "1",
                "reserved": "1",
                "available": "0",
                "percentage": 100.0,
            },
        ),
        (
            "2001:db8:100::/64",
            [("2001:db8:100::1", "allocated"), ("2001:db8:100::2", "reserved")],
            {
                "total": "18446744073709551616",
                "usable": "18446744073709551616",
                "allocated": "1",
                "reserved": "1",
                "available": "18446744073709551614",
                "percentage": 0.0,
            },
        ),
    ],
)
def test_http_utilization_counts_are_independent(client, cidr, addresses, expected):
    created = subnet(client, cidr=cidr)
    for address, status in addresses:
        ip(client, created["id"], address, status)

    response = client.get(f"{TEST_PREFIX}/subnets/{created['id']}/utilization")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_addresses"] == expected["total"]
    assert body["usable_addresses"] == expected["usable"]
    assert body["allocated_addresses"] == expected["allocated"]
    assert body["reserved_addresses"] == expected["reserved"]
    assert body["available_addresses"] == expected["available"]
    assert body["utilization_percentage"] == expected["percentage"]


@pytest.mark.parametrize(
    ("method", "path", "payload", "expected"),
    [
        ("get", "/subnets/00000000-0000-0000-0000-000000000001", None, 404),
        ("post", "/subnets", {"name": "bad", "cidr": "10.0.0.1/24"}, 422),
        ("post", "/subnets", {"name": "bad", "cidr": "10.0.0.0/24"}, 201),
    ],
)
def test_http_404_and_422(client, method, path, payload, expected):
    if method == "get":
        response = client.get(TEST_PREFIX + path)
    else:
        response = client.post(TEST_PREFIX + path, json=payload)
    assert response.status_code == expected


def test_duplicate_cidr_overlap_and_rollback(client):
    subnet(client)
    duplicate = client.post(
        f"{TEST_PREFIX}/subnets", json={"name": "same", "cidr": "198.51.100.0/29"}
    )
    overlap = client.post(
        f"{TEST_PREFIX}/subnets",
        json={"name": "overlap", "cidr": "198.51.100.0/30"},
    )
    assert duplicate.status_code == overlap.status_code == 409
    assert duplicate.json()["error"]["code"] == "SUBNET_CIDR_CONFLICT"
    assert overlap.json()["error"]["code"] == "SUBNET_CIDR_OVERLAP"
    assert client.get(f"{TEST_PREFIX}/subnets").json()["total"] == 1


def test_services_use_independent_sessions_and_status_lock(test_engine):
    with Session(test_engine) as first, Session(test_engine) as second:
        created = SubnetService(first).create(
            __import__("app.schemas", fromlist=["SubnetCreate"]).SubnetCreate(
                name="locked", cidr="203.0.113.0/29"
            )
        )
        first.commit()
        assert SubnetService(second).get_by_id(created.id, lock=True).id == created.id
        assert first.connection().exec_driver_sql("SELECT 1").scalar() == 1


def test_concurrent_service_address_creation_allows_one_commit(test_engine):
    with Session(test_engine) as session:
        created = SubnetService(session).create(
            __import__("app.schemas", fromlist=["SubnetCreate"]).SubnetCreate(
                name="concurrent", cidr="203.0.114.0/29"
            )
        )
        session.commit()
        subnet_id = created.id

    def create_address():
        from app.schemas import IPAddressCreate

        with Session(test_engine) as session:
            try:
                IPAddressService(session).create(
                    IPAddressCreate(subnet_id=subnet_id, address="203.0.114.1")
                )
                return True
            except Exception as error:
                session.rollback()
                return type(error).__name__
            return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: create_address(), range(2)))
    assert sorted(results, key=str) == ["ConflictError", True]


def test_concurrent_service_subnet_creation_maps_duplicate_constraint(test_engine):
    barrier = Barrier(2)

    def create_subnet():
        from app.schemas import SubnetCreate

        with Session(test_engine) as session:
            barrier.wait(timeout=5)
            try:
                SubnetService(session).create(
                    SubnetCreate(name="same", cidr="203.0.115.0/29")
                )
                session.commit()
                return "created"
            except Exception as error:
                session.rollback()
                return getattr(error, "code", type(error).__name__)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: create_subnet(), range(2)))
    assert sorted(results) == ["SUBNET_CIDR_CONFLICT", "created"]


def test_concurrent_allocation_and_status_change_are_serialized(test_engine):
    from app.schemas import IPAddressCreate, SubnetCreate, SubnetUpdate

    with Session(test_engine) as session:
        subnet = SubnetService(session).create(
            SubnetCreate(name="status-race", cidr="203.0.116.0/29")
        )
        session.commit()
        subnet_id = subnet.id
    barrier = Barrier(2)

    def allocate():
        with Session(test_engine) as session:
            barrier.wait(timeout=5)
            try:
                IPAddressService(session).create(
                    IPAddressCreate(subnet_id=subnet_id, address="203.0.116.1")
                )
                return "allocated"
            except Exception as error:
                session.rollback()
                return type(error).__name__

    def reserve():
        with Session(test_engine) as session:
            barrier.wait(timeout=5)
            try:
                SubnetService(session).update(
                    subnet_id, SubnetUpdate(status="reserved")
                )
                session.commit()
                return "reserved"
            except Exception as error:
                session.rollback()
                return type(error).__name__

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(allocate), executor.submit(reserve)]
        results = [future.result(timeout=5) for future in futures]
    assert sorted(results) in (
        ["ValidationError", "allocated"],
        ["ValidationError", "reserved"],
        ["allocated", "reserved"],
    )


def test_concurrent_allocation_and_subnet_delete_preserve_referential_integrity(
    test_engine,
):
    from app.schemas import IPAddressCreate, SubnetCreate

    with Session(test_engine) as session:
        subnet = SubnetService(session).create(
            SubnetCreate(name="delete-race", cidr="203.0.117.0/29")
        )
        session.commit()
        subnet_id = subnet.id
    barrier = Barrier(2)

    def allocate():
        with Session(test_engine) as session:
            barrier.wait(timeout=5)
            try:
                IPAddressService(session).create(
                    IPAddressCreate(subnet_id=subnet_id, address="203.0.117.1")
                )
                return "allocated"
            except Exception as error:
                session.rollback()
                return type(error).__name__

    def delete():
        with Session(test_engine) as session:
            barrier.wait(timeout=5)
            try:
                SubnetService(session).delete(subnet_id)
                return "deleted"
            except Exception as error:
                session.rollback()
                return type(error).__name__

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(allocate), executor.submit(delete)]
        results = [future.result(timeout=5) for future in futures]
    assert sorted(results) in (
        ["ConflictError", "allocated"],
        ["NotFoundError", "allocated"],
        ["ConflictError", "deleted"],
        ["NotFoundError", "deleted"],
    )


def test_delete_ip_and_missing_resources_return_204_and_404(client):
    created = subnet(client)
    address = ip(client, created["id"], "198.51.100.1")
    assert (
        client.delete(f"{TEST_PREFIX}/ip-addresses/{address['id']}").status_code == 204
    )
    assert client.get(f"{TEST_PREFIX}/ip-addresses/{address['id']}").status_code == 404
    assert client.delete(f"{TEST_PREFIX}/subnets/{created['id']}").status_code == 204
