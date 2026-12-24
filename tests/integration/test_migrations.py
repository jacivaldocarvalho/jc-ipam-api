from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

TEST_URL = "postgresql+psycopg://jc_ipam_test:jc_ipam_test@127.0.0.1:5434/jc_ipam_test"
engine = create_engine(TEST_URL, pool_pre_ping=True)


@pytest.fixture(autouse=True)
def isolate_database():
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM ip_addresses"))
        connection.execute(text("DELETE FROM subnets"))
    yield
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM ip_addresses"))
        connection.execute(text("DELETE FROM subnets"))


def insert_subnet(connection, cidr: str) -> str:
    subnet_id = str(uuid4())
    connection.execute(
        text("INSERT INTO subnets (id, name, cidr) VALUES (:id, :name, :cidr)"),
        {"id": subnet_id, "name": cidr, "cidr": cidr},
    )
    return subnet_id


def test_ipv4_ipv6_and_lowercase_enum_defaults():
    with engine.begin() as connection:
        subnet_id = insert_subnet(connection, "10.20.0.0/24")
        connection.execute(
            text(
                "INSERT INTO ip_addresses (id, subnet_id, address) "
                "VALUES (:id, :subnet_id, :address)"
            ),
            {"id": str(uuid4()), "subnet_id": subnet_id, "address": "10.20.0.1/32"},
        )
        ipv6_subnet = insert_subnet(connection, "2001:db8:1::/64")
        connection.execute(
            text(
                "INSERT INTO ip_addresses (id, subnet_id, address, status) "
                "VALUES (:id, :subnet_id, :address, 'reserved')"
            ),
            {
                "id": str(uuid4()),
                "subnet_id": ipv6_subnet,
                "address": "2001:db8:1::1/128",
            },
        )
        assert sorted(
            connection.execute(text("SELECT status FROM subnets")).scalars()
        ) == [
            "active",
            "active",
        ]
        assert sorted(
            connection.execute(text("SELECT status FROM ip_addresses")).scalars()
        ) == [
            "allocated",
            "reserved",
        ]


def test_duplicate_and_overlapping_values_are_rejected_but_disjoint_networks_work():
    with engine.connect() as connection:
        transaction = connection.begin()
        subnet_id = insert_subnet(connection, "10.30.0.0/24")
        insert_subnet(connection, "10.31.0.0/24")
        with pytest.raises(IntegrityError):
            insert_subnet(connection, "10.30.0.0/25")
        transaction.rollback()

    with engine.begin() as connection:
        subnet_id = insert_subnet(connection, "10.30.0.0/24")
        connection.execute(
            text(
                "INSERT INTO ip_addresses (id, subnet_id, address) "
                "VALUES (:id, :subnet_id, '10.30.0.1/32')"
            ),
            {"id": str(uuid4()), "subnet_id": subnet_id},
        )
    with pytest.raises(IntegrityError):
        with engine.begin() as duplicate_connection:
            duplicate_connection.execute(
                text(
                    "INSERT INTO ip_addresses (id, subnet_id, address) "
                    "VALUES (:id, :subnet_id, '10.30.0.1/32')"
                ),
                {"id": str(uuid4()), "subnet_id": subnet_id},
            )

    with engine.begin() as connection:
        insert_subnet(connection, "10.31.0.0/24")
    with pytest.raises(IntegrityError) as duplicate_subnet:
        with engine.begin() as connection:
            insert_subnet(connection, "10.31.0.0/24")
    assert duplicate_subnet.value.orig.diag.constraint_name == "uq_subnets_cidr"


def test_host_only_check_fk_restrict_and_rollback():
    with engine.connect() as connection:
        transaction = connection.begin()
        subnet_id = insert_subnet(connection, "10.40.0.0/24")
        with pytest.raises(IntegrityError):
            connection.execute(
                text(
                    "INSERT INTO ip_addresses (id, subnet_id, address) "
                    "VALUES (:id, :subnet_id, '10.40.0.0/24')"
                ),
                {"id": str(uuid4()), "subnet_id": subnet_id},
            )
        transaction.rollback()

    with engine.begin() as connection:
        subnet_id = insert_subnet(connection, "10.41.0.0/24")
        connection.execute(
            text(
                "INSERT INTO ip_addresses (id, subnet_id, address) "
                "VALUES (:id, :subnet_id, '10.41.0.1/32')"
            ),
            {"id": str(uuid4()), "subnet_id": subnet_id},
        )
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM subnets WHERE id = :id"), {"id": subnet_id}
            )
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO ip_addresses (id, subnet_id, address) "
                    "VALUES (:id, :subnet_id, '10.41.0.1/32')"
                ),
                {
                    "id": str(uuid4()),
                    "subnet_id": "00000000-0000-0000-0000-000000000001",
                },
            )


def test_concurrent_duplicate_address_allows_only_one_commit():
    with engine.begin() as connection:
        subnet_id = insert_subnet(connection, "10.42.0.0/24")

    def insert_in_transaction():
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(
                    text(
                        "INSERT INTO ip_addresses (id, subnet_id, address) "
                        "VALUES (:id, :subnet_id, '10.42.0.1/32')"
                    ),
                    {"id": str(uuid4()), "subnet_id": subnet_id},
                )
                transaction.commit()
                return True
            except IntegrityError:
                transaction.rollback()
                return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: insert_in_transaction(), range(2)))
    assert sorted(results) == [False, True]
