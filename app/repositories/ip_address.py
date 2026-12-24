from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import IPAddress, IPAddressStatus


class IPAddressRepository:
    _MUTABLE_FIELDS = frozenset({"hostname", "description", "status"})

    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, address: IPAddress) -> IPAddress:
        self.session.add(address)
        self.session.flush()
        self.session.refresh(address)
        return address

    def get_by_id(self, address_id: UUID) -> IPAddress | None:
        return self.session.get(IPAddress, address_id)

    def get_by_address(self, address: object) -> IPAddress | None:
        statement = select(IPAddress).where(IPAddress.address == address)
        return self.session.scalars(statement).one_or_none()

    def list(
        self,
        limit: int,
        offset: int,
        subnet_id: UUID | None = None,
        status: IPAddressStatus | None = None,
    ) -> list[IPAddress]:
        statement = select(IPAddress)
        if subnet_id is not None:
            statement = statement.where(IPAddress.subnet_id == subnet_id)
        if status is not None:
            statement = statement.where(IPAddress.status == status.value)
        statement = statement.order_by(IPAddress.created_at.asc(), IPAddress.id.asc())
        statement = statement.limit(limit).offset(offset)
        return list(self.session.scalars(statement).all())

    def list_count(
        self, subnet_id: UUID | None = None, status: IPAddressStatus | None = None
    ) -> int:
        statement = select(func.count()).select_from(IPAddress)
        if subnet_id is not None:
            statement = statement.where(IPAddress.subnet_id == subnet_id)
        if status is not None:
            statement = statement.where(IPAddress.status == status.value)
        return self.session.execute(statement).scalar_one()

    def update(self, address: IPAddress, data: Mapping[str, object]) -> IPAddress:
        unknown = set(data) - self._MUTABLE_FIELDS
        if unknown:
            raise ValueError(
                f"immutable or unknown IP address fields: {sorted(unknown)}"
            )
        for field, value in data.items():
            setattr(address, field, value)
        self.session.flush()
        self.session.refresh(address)
        return address

    def delete(self, address: IPAddress) -> None:
        self.session.delete(address)
        self.session.flush()

    def count(
        self,
        subnet_id: UUID | None = None,
        status: IPAddressStatus | None = None,
    ) -> int:
        statement = select(func.count()).select_from(IPAddress)
        if subnet_id is not None:
            statement = statement.where(IPAddress.subnet_id == subnet_id)
        if status is not None:
            statement = statement.where(IPAddress.status == status.value)
        return self.session.execute(statement).scalar_one()
