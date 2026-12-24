from datetime import UTC, datetime
from decimal import Decimal
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_network
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
)

from app.models import IPAddressStatus, SubnetStatus

IP = IPv4Address | IPv6Address
CIDR = IPv4Network | IPv6Network


def _strict_cidr(value: str | CIDR) -> CIDR:
    if isinstance(value, (IPv4Network, IPv6Network)):
        return value
    try:
        return ip_network(value, strict=True)
    except ValueError as error:
        raise ValueError("cidr must be a strict network") from error


def _decimal_string(value: str) -> str:
    try:
        number = Decimal(value)
    except Exception as error:
        raise ValueError("must be a decimal string") from error
    if not number.is_finite() or number < 0:
        raise ValueError("must be a non-negative decimal string")
    return str(number)


def _utc_timestamp(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware UTC")
    if value.utcoffset().total_seconds() != 0:
        raise ValueError("timestamp must be UTC")
    return value.astimezone(UTC)


StrictCIDR = Annotated[CIDR, BeforeValidator(_strict_cidr)]
DecimalString = Annotated[str, AfterValidator(_decimal_string)]
UtilizationPercentage = Annotated[
    Decimal,
    Field(ge=0, le=100),
    PlainSerializer(float, return_type=float, when_used="json"),
]
UTCTimestamp = Annotated[datetime, AfterValidator(_utc_timestamp)]


class _Schema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class SubnetCreate(_Schema):
    name: str = Field(min_length=1, max_length=255)
    cidr: StrictCIDR
    description: str | None = None
    location: str | None = Field(default=None, max_length=255)
    status: SubnetStatus = SubnetStatus.ACTIVE


class SubnetUpdate(_Schema):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    location: str | None = Field(default=None, max_length=255)
    status: SubnetStatus | None = None


class SubnetRead(SubnetCreate):
    id: UUID
    created_at: UTCTimestamp
    updated_at: UTCTimestamp

    model_config = ConfigDict(from_attributes=True)


class SubnetList(_Schema):
    items: list[SubnetRead]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class IPAddressCreate(_Schema):
    subnet_id: UUID
    address: IP
    hostname: str | None = Field(default=None, max_length=255)
    description: str | None = None
    status: IPAddressStatus = IPAddressStatus.ALLOCATED


class IPAddressUpdate(_Schema):
    hostname: str | None = Field(default=None, max_length=255)
    description: str | None = None
    status: IPAddressStatus | None = None


class IPAddressRead(IPAddressCreate):
    id: UUID
    created_at: UTCTimestamp
    updated_at: UTCTimestamp

    model_config = ConfigDict(from_attributes=True)


class IPAddressList(_Schema):
    items: list[IPAddressRead]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class SubnetUtilization(_Schema):
    subnet_id: UUID
    total_addresses: DecimalString
    usable_addresses: DecimalString
    allocated_addresses: DecimalString
    reserved_addresses: DecimalString
    available_addresses: DecimalString
    utilization_percentage: UtilizationPercentage
