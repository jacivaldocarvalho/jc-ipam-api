from ipaddress import ip_address, ip_network

import pytest

from app.core.validators import (
    validate_ip_compatibility,
    validate_ip_in_subnet,
    validate_usable_ip,
)


@pytest.mark.parametrize(
    ("address", "subnet"),
    [
        ("192.0.2.10", "192.0.2.0/24"),
        ("192.0.2.0", "192.0.2.0/31"),
        ("192.0.2.1", "192.0.2.0/31"),
        ("192.0.2.255", "192.0.2.255/32"),
        ("2001:db8::1", "2001:db8::/64"),
        ("2001:db8::", "2001:db8::/127"),
        ("2001:db8::", "2001:db8::/128"),
    ],
)
def test_validate_usable_ip_accepts_valid_boundaries(address, subnet):
    parsed_address = ip_address(address)
    parsed_subnet = ip_network(subnet)

    assert validate_usable_ip(parsed_address, parsed_subnet) == parsed_address


@pytest.mark.parametrize(
    ("address", "subnet"),
    [
        ("192.0.2.0", "192.0.2.0/24"),
        ("192.0.2.255", "192.0.2.0/24"),
        ("192.0.2.10", "198.51.100.0/24"),
        ("2001:db8::1", "192.0.2.0/24"),
        ("192.0.2.1", "2001:db8::/64"),
        ("2001:db8::1%eth0", "2001:db8::/64"),
    ],
)
def test_validate_usable_ip_rejects_invalid_addresses(address, subnet):
    with pytest.raises(ValueError):
        validate_usable_ip(ip_address(address), ip_network(subnet))


def test_membership_and_compatibility_validators_return_original_address():
    address = ip_address("2001:db8::1")
    subnet = ip_network("2001:db8::/64")

    assert validate_ip_compatibility(address, subnet) is address
    assert validate_ip_in_subnet(address, subnet) is address


def test_membership_validator_rejects_outside_address():
    with pytest.raises(ValueError, match="does not belong"):
        validate_ip_in_subnet(ip_address("192.0.2.1"), ip_network("198.51.100.0/24"))
