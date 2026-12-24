from datetime import datetime
from enum import StrEnum
from ipaddress import IPv4Address, IPv6Address
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.subnet import Subnet


class IPAddressStatus(StrEnum):
    ALLOCATED = "allocated"
    RESERVED = "reserved"


class IPAddress(Base):
    __tablename__ = "ip_addresses"
    __table_args__ = (
        CheckConstraint(
            "(family(address) = 4 AND masklen(address) = 32) OR "
            "(family(address) = 6 AND masklen(address) = 128)",
            name="ck_ip_addresses_host_only",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    subnet_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("subnets.id", ondelete="RESTRICT", name="fk_ip_addresses_subnet_id"),
        nullable=False,
        index=True,
    )
    address: Mapped[IPv4Address | IPv6Address] = mapped_column(
        INET, nullable=False, unique=True
    )
    hostname: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[IPAddressStatus] = mapped_column(
        Enum(
            IPAddressStatus,
            name="ip_address_status",
            native_enum=True,
            values_callable=lambda enum: [member.value for member in enum],
        ),
        nullable=False,
        default=IPAddressStatus.ALLOCATED,
        server_default=text("'allocated'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    subnet: Mapped["Subnet"] = relationship(back_populates="ip_addresses")
