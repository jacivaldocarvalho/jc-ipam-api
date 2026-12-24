from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Enum, String, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import CIDR, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.ip_address import IPAddress


class SubnetStatus(StrEnum):
    ACTIVE = "active"
    RESERVED = "reserved"
    DEPRECATED = "deprecated"


class Subnet(Base):
    __tablename__ = "subnets"
    __table_args__ = (
        ExcludeConstraint(
            ("cidr", "&&"),
            using="gist",
            ops={"cidr": "inet_ops"},
            name="ex_subnets_cidr_no_overlap",
        ),
        CheckConstraint(
            "masklen(cidr) BETWEEN 0 AND 128",
            name="ck_subnets_cidr_valid_mask",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    cidr: Mapped[str] = mapped_column(CIDR, nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[SubnetStatus] = mapped_column(
        Enum(
            SubnetStatus,
            name="subnet_status",
            native_enum=True,
            values_callable=lambda enum: [member.value for member in enum],
        ),
        nullable=False,
        default=SubnetStatus.ACTIVE,
        server_default=text("'active'"),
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

    ip_addresses: Mapped[list["IPAddress"]] = relationship(
        back_populates="subnet", passive_deletes=True
    )
