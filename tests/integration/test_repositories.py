from collections.abc import Generator

import pytest
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus
from app.repositories import IPAddressRepository, SubnetRepository


@pytest.fixture(scope="module")
def test_engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        URL.create(
            drivername="postgresql+psycopg",
            username="jc_ipam_test",
            password="jc_ipam_test",
            host="127.0.0.1",
            port=5434,
            database="jc_ipam_test",
        ),
        connect_args={"connect_timeout": 2},
    )
    try:
        with engine.connect() as connection:
            assert (
                connection.execute(text("SELECT current_database()")).scalar_one()
                == "jc_ipam_test"
            )
            table_exists = connection.execute(
                text("SELECT to_regclass('public.subnets')")
            ).scalar_one()
        if table_exists != "subnets":
            raise RuntimeError("jc_ipam_test is not migrated")
    except Exception as error:
        engine.dispose()
        pytest.fail(
            f"jc_ipam_test PostgreSQL is unavailable or not migrated: {error}",
            pytrace=False,
        )
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Generator[Session, None, None]:
    with test_engine.connect() as connection:
        transaction = connection.begin()
        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )
        try:
            yield session
        finally:
            session.close()
            if transaction.is_active:
                transaction.rollback()


def test_repositories_crud_queries_counts_and_transaction_isolation(db_session):
    subnet_repository = SubnetRepository(db_session)
    ip_repository = IPAddressRepository(db_session)
    subnet = subnet_repository.create(
        Subnet(name="Integration", cidr="198.51.100.0/24", status=SubnetStatus.ACTIVE)
    )
    address = ip_repository.create(
        IPAddress(
            subnet_id=subnet.id,
            address="198.51.100.10",
            status=IPAddressStatus.ALLOCATED,
        )
    )

    assert subnet_repository.get_by_cidr("198.51.100.0/24") is subnet
    assert ip_repository.get_by_address("198.51.100.10") is address
    assert subnet_repository.find_overlapping("198.51.100.0/25") == [subnet]
    assert subnet_repository.count_ips(subnet.id) == 1
    assert subnet_repository.count_ips(subnet.id, IPAddressStatus.ALLOCATED) == 1
    assert ip_repository.count(subnet.id, IPAddressStatus.ALLOCATED) == 1

    db_session.rollback()
    assert ip_repository.get_by_address("198.51.100.10") is None
