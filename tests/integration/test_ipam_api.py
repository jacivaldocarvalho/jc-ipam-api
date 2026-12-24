from concurrent.futures import ThreadPoolExecutor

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
    assert (
        client.post(
            f"{TEST_PREFIX}/subnets", json={"name": "same", "cidr": "198.51.100.0/29"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"{TEST_PREFIX}/subnets",
            json={"name": "overlap", "cidr": "198.51.100.0/30"},
        ).status_code
        == 409
    )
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


def test_delete_ip_and_missing_resources_return_204_and_404(client):
    created = subnet(client)
    address = ip(client, created["id"], "198.51.100.1")
    assert (
        client.delete(f"{TEST_PREFIX}/ip-addresses/{address['id']}").status_code == 204
    )
    assert client.get(f"{TEST_PREFIX}/ip-addresses/{address['id']}").status_code == 404
    assert client.delete(f"{TEST_PREFIX}/subnets/{created['id']}").status_code == 204
