from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus
from app.schemas import IPAddressCreate, IPAddressUpdate, SubnetCreate, SubnetUpdate
from app.services import IPAddressService, SubnetService


def _session():
    session = Mock(spec=Session)
    session.commit.return_value = None
    session.rollback.return_value = None
    return session


def test_subnet_service_create_update_delete_and_rules(monkeypatch):
    session = _session()
    service = SubnetService(session)
    subnet = Subnet(
        id=uuid4(), name="x", cidr="192.0.2.0/24", status=SubnetStatus.ACTIVE
    )
    service.repository.find_overlapping = Mock(return_value=[])
    service.repository.create = Mock(return_value=subnet)
    assert service.create(SubnetCreate(name="x", cidr="192.0.2.0/24")) is subnet
    service.repository.get_by_id = Mock(return_value=subnet)
    service.repository.update = Mock(return_value=subnet)
    assert service.update(subnet.id, SubnetUpdate(name="y")) is subnet
    service.repository.count_ips = Mock(return_value=0)
    service.repository.delete = Mock()
    service.delete(subnet.id)
    with pytest.raises(ConflictError):
        service.repository.find_overlapping.return_value = [subnet]
        service.create(SubnetCreate(name="x", cidr="192.0.2.0/24"))
    with pytest.raises(ValidationError):
        service.repository.count_ips.return_value = 1
        service.update(subnet.id, SubnetUpdate(status=SubnetStatus.RESERVED))
    with pytest.raises(ConflictError):
        service.repository.count_ips.return_value = 1
        service.delete(subnet.id)


def test_subnet_service_not_found_empty_update_and_reserved_status(monkeypatch):
    service = SubnetService(_session())
    service.repository.get_by_id = Mock(return_value=None)
    with pytest.raises(NotFoundError):
        service.get_by_id(uuid4())
    with pytest.raises(ValidationError):
        service.update(uuid4(), SubnetUpdate())
    service.repository.list = Mock(return_value=[])
    service.repository.count = Mock(return_value=0)
    assert service.list() == ([], 0)


def test_ip_service_lists_with_pagination_filters():
    service = IPAddressService(_session())
    service.repository.list = Mock(return_value=[])
    service.repository.list_count = Mock(return_value=0)
    assert service.list() == ([], 0)


@pytest.mark.parametrize(
    ("cidr", "counts", "total", "usable"),
    [
        ("192.0.2.0/24", (10, 2), "256", "254"),
        ("192.0.2.0/31", (1, 1), "2", "2"),
        ("2001:db8::/64", (1, 1), str(2**64), str(2**64)),
        ("0.0.0.0/0", (0, 0), str(2**32), str(2**32 - 2)),
    ],
)
def test_subnet_utilization_exact_capacity_and_counts(cidr, counts, total, usable):
    service = SubnetService(_session())
    subnet = Subnet(id=uuid4(), name="x", cidr=cidr, status=SubnetStatus.ACTIVE)
    service.repository.get_by_id = Mock(return_value=subnet)
    service.repository.utilization_counts = Mock(return_value=counts)
    result = service.utilization(subnet.id)
    assert result.total_addresses == total
    assert result.usable_addresses == usable
    assert result.available_addresses == str(int(usable) - sum(counts))


def test_subnet_utilization_rejects_inconsistent_occupancy():
    service = SubnetService(_session())
    subnet = Subnet(id=uuid4(), name="x", cidr="192.0.2.0/30")
    service.repository.get_by_id = Mock(return_value=subnet)
    service.repository.utilization_counts = Mock(return_value=(3, 1))
    with pytest.raises(ValidationError):
        service.utilization(subnet.id)


def test_ip_service_create_update_delete_and_status_rules():
    session = _session()
    service = IPAddressService(session)
    subnet = Subnet(
        id=uuid4(), name="x", cidr="192.0.2.0/24", status=SubnetStatus.ACTIVE
    )
    address = IPAddress(id=uuid4(), subnet_id=subnet.id, address="192.0.2.10")
    service.subnets.get_by_id = Mock(return_value=subnet)
    service.repository.create = Mock(return_value=address)
    payload = IPAddressCreate(subnet_id=subnet.id, address="192.0.2.10")
    assert service.create(payload) is address
    service.repository.get_by_id = Mock(return_value=address)
    service.repository.update = Mock(return_value=address)
    assert (
        service.update(address.id, IPAddressUpdate(status=IPAddressStatus.RESERVED))
        is address
    )
    service.repository.delete = Mock()
    service.delete(address.id)
    assert session.commit.call_count == 3


@pytest.mark.parametrize("status", [SubnetStatus.RESERVED, SubnetStatus.DEPRECATED])
def test_ip_service_rejects_new_allocation_for_non_active_subnets(status):
    service = IPAddressService(_session())
    subnet = Subnet(id=uuid4(), name="x", cidr="192.0.2.0/24", status=status)
    service.subnets.get_by_id = Mock(return_value=subnet)
    payload = IPAddressCreate(subnet_id=subnet.id, address="192.0.2.10")
    with pytest.raises(ValidationError):
        service.create(payload)


def test_ip_service_reserved_subnet_accepts_only_reserved_and_not_found():
    service = IPAddressService(_session())
    subnet = Subnet(
        id=uuid4(), name="x", cidr="192.0.2.0/24", status=SubnetStatus.RESERVED
    )
    service.subnets.get_by_id = Mock(return_value=subnet)
    with pytest.raises(ValidationError):
        service.create(IPAddressCreate(subnet_id=subnet.id, address="192.0.2.10"))
    service.subnets.get_by_id.return_value = None
    with pytest.raises(NotFoundError):
        service.create(IPAddressCreate(subnet_id=subnet.id, address="192.0.2.10"))


def test_ip_service_rejects_allocation_on_reserved_subnet_and_not_found_update():
    service = IPAddressService(_session())
    address = IPAddress(id=uuid4(), subnet_id=uuid4(), address="192.0.2.10")
    service.repository.get_by_id = Mock(return_value=address)
    service.subnets.get_by_id = Mock(
        return_value=Subnet(status=SubnetStatus.RESERVED, name="x", cidr="192.0.2.0/24")
    )
    with pytest.raises(ValidationError):
        service.update(address.id, IPAddressUpdate(status=IPAddressStatus.ALLOCATED))
    service.repository.get_by_id.return_value = None
    with pytest.raises(NotFoundError):
        service.get_by_id(address.id)
    with pytest.raises(ValidationError):
        service.update(address.id, IPAddressUpdate())
    service.repository.get_by_id.return_value = address
    service.subnets.get_by_id.return_value = Subnet(
        status=SubnetStatus.ACTIVE, name="x", cidr="192.0.2.0/24"
    )
    service.repository.update = Mock(return_value=address)
    assert (
        service.update(address.id, IPAddressUpdate(status=IPAddressStatus.ALLOCATED))
        is address
    )
    service.repository.get_by_id.return_value = None
    with pytest.raises(NotFoundError):
        service.delete(address.id)
