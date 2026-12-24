import json
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from ipaddress import ip_address, ip_network
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus
from app.schemas import (
    IPAddressCreate,
    IPAddressList,
    IPAddressRead,
    IPAddressUpdate,
    SubnetCreate,
    SubnetList,
    SubnetRead,
    SubnetUpdate,
    SubnetUtilization,
)


def test_create_schemas_validate_native_network_types_and_defaults():
    subnet = SubnetCreate(name="  Core  ", cidr="192.0.2.0/24")
    address = IPAddressCreate(subnet_id=uuid4(), address="192.0.2.10")

    assert subnet.name == "Core"
    assert subnet.cidr == ip_network("192.0.2.0/24")
    assert subnet.status is SubnetStatus.ACTIVE
    assert address.address == ip_address("192.0.2.10")
    assert address.status is IPAddressStatus.ALLOCATED
    network = ip_network("198.51.100.0/24")
    assert SubnetCreate(name="Core", cidr=network).cidr == network


@pytest.mark.parametrize(
    "payload", [{"name": "x", "cidr": "192.0.2.1/24"}, {"name": "x", "cidr": "bad"}]
)
def test_subnet_rejects_non_strict_cidr(payload):
    with pytest.raises(ValidationError):
        SubnetCreate(**payload)


@pytest.mark.parametrize("address", ["192.0.2.1/32", "::1/128", "not-an-ip"])
def test_ip_address_rejects_networks_and_invalid_values(address):
    with pytest.raises(ValidationError):
        IPAddressCreate(subnet_id=uuid4(), address=address)


def test_update_distinguishes_omitted_from_explicit_null_and_forbids_immutable_fields():
    assert SubnetUpdate().model_dump(exclude_unset=True) == {}
    assert SubnetUpdate(description=None).model_dump(exclude_unset=True) == {
        "description": None
    }
    assert IPAddressUpdate(hostname=None).model_dump(exclude_unset=True) == {
        "hostname": None
    }

    for model, field in [
        (SubnetUpdate, "cidr"),
        (IPAddressUpdate, "address"),
        (IPAddressUpdate, "subnet_id"),
    ]:
        with pytest.raises(ValidationError):
            model(**{field: "192.0.2.0/24" if field == "cidr" else uuid4()})


def test_read_schemas_load_orm_and_require_utc_timestamps():
    now = datetime.now(UTC)
    subnet = Subnet(
        id=uuid4(),
        name="Core",
        cidr="192.0.2.0/24",
        status=SubnetStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    address = IPAddress(
        id=uuid4(),
        subnet_id=subnet.id,
        address=ip_address("192.0.2.10"),
        status=IPAddressStatus.ALLOCATED,
        created_at=now,
        updated_at=now,
    )

    assert SubnetRead.model_validate(subnet).id == subnet.id
    assert IPAddressRead.model_validate(address).address == address.address
    with pytest.raises(ValidationError):
        SubnetRead.model_validate({**subnet.__dict__, "created_at": datetime.now()})
    with pytest.raises(ValidationError):
        SubnetRead.model_validate(
            {
                **subnet.__dict__,
                "created_at": datetime.now(timezone(timedelta(hours=1))),
            }
        )


@pytest.mark.parametrize("model", [SubnetList, IPAddressList])
def test_lists_validate_pagination(model):
    with pytest.raises(ValidationError):
        model(items=[], total=0, limit=0, offset=0)
    with pytest.raises(ValidationError):
        model(items=[], total=-1, limit=1, offset=-1)


def test_utilization_uses_decimal_strings_and_forbids_extra_fields():
    result = SubnetUtilization(
        subnet_id=uuid4(),
        total_addresses="256",
        usable_addresses="254",
        allocated_addresses="2.0",
        reserved_addresses="1",
        available_addresses="251",
        utilization_percentage="0.78125",
    )
    assert result.total_addresses == "256"
    assert result.usable_addresses == "254"
    assert result.reserved_addresses == "1"
    assert str(result.utilization_percentage) == "0.78125"
    serialized = json.loads(result.model_dump_json())
    assert isinstance(serialized["utilization_percentage"], float)
    assert isinstance(serialized["total_addresses"], str)
    with pytest.raises(ValidationError):
        SubnetUtilization(
            subnet_id=uuid4(),
            total_addresses="-1",
            usable_addresses="0",
            allocated_addresses="0",
            reserved_addresses="0",
            available_addresses="0",
            utilization_percentage="0",
        )


@pytest.mark.parametrize("value", ["bad", "Infinity"])
def test_utilization_rejects_invalid_decimal_strings(value):
    with pytest.raises(ValidationError):
        SubnetUtilization(
            subnet_id=uuid4(),
            total_addresses=value,
            usable_addresses="0",
            allocated_addresses="0",
            reserved_addresses="0",
            available_addresses="0",
            utilization_percentage="0",
        )


def test_utilization_supports_ipv6_64_capacity_without_precision_loss():
    capacity = str(2**64)
    result = SubnetUtilization(
        subnet_id=uuid4(),
        total_addresses=capacity,
        usable_addresses=str(2**64 - 2),
        allocated_addresses="1",
        reserved_addresses="1",
        available_addresses=str(2**64 - 4),
        utilization_percentage="0.0000000000000000001",
    )

    assert result.total_addresses == capacity
    assert result.usable_addresses == str(2**64 - 2)
    assert result.utilization_percentage == Decimal("0.0000000000000000001")


@pytest.mark.parametrize("percentage", ["-0.01", "100.01", "NaN", "Infinity"])
def test_utilization_rejects_percentage_out_of_range_or_non_finite(percentage):
    with pytest.raises(ValidationError):
        SubnetUtilization(
            subnet_id=uuid4(),
            total_addresses="1",
            usable_addresses="1",
            allocated_addresses="0",
            reserved_addresses="0",
            available_addresses="1",
            utilization_percentage=percentage,
        )


def test_utilization_rejects_extra_fields():
    with pytest.raises(ValidationError):
        SubnetUtilization(
            subnet_id=uuid4(),
            total_addresses="1",
            usable_addresses="1",
            allocated_addresses="0",
            reserved_addresses="0",
            available_addresses="1",
            utilization_percentage="0",
            extra=1,
        )
