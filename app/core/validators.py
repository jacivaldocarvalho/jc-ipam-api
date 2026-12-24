from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network

IPAddress = IPv4Address | IPv6Address
IPNetwork = IPv4Network | IPv6Network


def validate_ip_compatibility(address: IPAddress, subnet: IPNetwork) -> IPAddress:
    """Validate that an address and network belong to the same IP family."""
    if address.version != subnet.version:
        raise ValueError("IP address and subnet must use the same IP version")
    return address


def validate_ip_in_subnet(address: IPAddress, subnet: IPNetwork) -> IPAddress:
    """Validate address membership without iterating over the network."""
    validate_ip_compatibility(address, subnet)
    if address not in subnet:
        raise ValueError("IP address does not belong to the subnet")
    return address


def validate_usable_ip(address: IPAddress, subnet: IPNetwork) -> IPAddress:
    """Validate that an address is usable according to the subnet family rules."""
    validate_ip_in_subnet(address, subnet)
    if isinstance(address, IPv6Address) and address.scope_id is not None:
        raise ValueError("IPv6 scope IDs are not supported")
    if isinstance(subnet, IPv4Network) and subnet.prefixlen <= 30:
        if address in (subnet.network_address, subnet.broadcast_address):
            raise ValueError("IPv4 network and broadcast addresses are not usable")
    return address
