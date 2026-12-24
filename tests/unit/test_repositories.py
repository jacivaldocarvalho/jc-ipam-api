from ipaddress import ip_address
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus
from app.repositories import IPAddressRepository, SubnetRepository


@pytest.fixture
def session():
    return Mock(spec=Session)


def test_subnet_repository_create_update_delete(session):
    repository = SubnetRepository(session)
    subnet = Subnet(name="Core", cidr="192.0.2.0/24", status=SubnetStatus.ACTIVE)

    assert repository.create(subnet) is subnet
    assert session.flush.called and session.refresh.called
    assert repository.update(subnet, {"name": "Core-2"}) is subnet
    repository.delete(subnet)
    session.delete.assert_called_once_with(subnet)


def test_ip_repository_create_update_delete(session):
    repository = IPAddressRepository(session)
    address = IPAddress(
        subnet_id=uuid4(),
        address=ip_address("192.0.2.10"),
        status=IPAddressStatus.ALLOCATED,
    )

    assert repository.create(address) is address
    assert repository.update(address, {"hostname": "host-1"}) is address
    repository.delete(address)
    session.delete.assert_called_once_with(address)


@pytest.mark.parametrize(
    ("repository", "entity", "field"),
    [
        (SubnetRepository, Subnet(name="x", cidr="192.0.2.0/24"), "cidr"),
        (
            IPAddressRepository,
            IPAddress(subnet_id=uuid4(), address=ip_address("192.0.2.1")),
            "address",
        ),
    ],
)
def test_repositories_reject_immutable_fields(session, repository, entity, field):
    with pytest.raises(ValueError, match="immutable"):
        repository(session).update(entity, {field: "changed"})


def test_repository_lookup_and_counts(session):
    session.get.return_value = "entity"
    session.scalars.return_value.one_or_none.return_value = "found"
    session.scalars.return_value.all.return_value = ["a"]
    session.execute.return_value.scalar_one.return_value = 3
    subnet_id = uuid4()
    address = ip_address("192.0.2.1")

    subnet_repository = SubnetRepository(session)
    ip_repository = IPAddressRepository(session)
    assert subnet_repository.get_by_id(subnet_id) == "found"
    assert subnet_repository.get_by_id(subnet_id, lock=True) == "found"
    assert subnet_repository.get_by_cidr("192.0.2.0/24") == "found"
    assert subnet_repository.find_overlapping("192.0.2.0/25") == ["a"]
    assert subnet_repository.list(20, 0, 4, SubnetStatus.ACTIVE) == ["a"]
    assert subnet_repository.list(20, 0, 4) == ["a"]
    assert subnet_repository.list(20, 0, status=SubnetStatus.ACTIVE) == ["a"]
    assert subnet_repository.count(6, SubnetStatus.RESERVED) == 3
    assert subnet_repository.count_ips(subnet_id) == 3
    assert subnet_repository.count_ips(subnet_id, IPAddressStatus.RESERVED) == 3
    assert ip_repository.get_by_id(subnet_id) == "entity"
    assert ip_repository.get_by_address(address) == "found"
    assert ip_repository.count() == 3
    assert ip_repository.count(subnet_id=subnet_id) == 3
    assert ip_repository.count(status=IPAddressStatus.RESERVED) == 3
    assert ip_repository.list(20, 0, subnet_id, IPAddressStatus.RESERVED) == ["a"]
    assert ip_repository.list(20, 0, subnet_id=subnet_id) == ["a"]
    assert ip_repository.list(20, 0, status=IPAddressStatus.RESERVED) == ["a"]
    assert ip_repository.list_count(subnet_id, IPAddressStatus.RESERVED) == 3
    assert ip_repository.list_count(subnet_id=subnet_id) == 3
    assert ip_repository.list_count(status=IPAddressStatus.RESERVED) == 3


def test_subnet_repository_utilization_counts(session):
    session.execute.return_value.one.return_value = (4, 2)

    assert SubnetRepository(session).utilization_counts(uuid4()) == (4, 2)
