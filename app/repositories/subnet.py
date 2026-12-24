from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus


class SubnetRepository:
    _MUTABLE_FIELDS = frozenset({"name", "description", "location", "status"})

    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, subnet: Subnet) -> Subnet:
        self.session.add(subnet)
        self.session.flush()
        self.session.refresh(subnet)
        return subnet

    def get_by_id(self, subnet_id: UUID, *, lock: bool = False) -> Subnet | None:
        statement = select(Subnet).where(Subnet.id == subnet_id)
        if lock:
            statement = statement.with_for_update()
        return self.session.scalars(statement).one_or_none()

    def get_by_cidr(self, cidr: object) -> Subnet | None:
        statement = select(Subnet).where(Subnet.cidr == cidr)
        return self.session.scalars(statement).one_or_none()

    @staticmethod
    def _apply_filters(statement, ip_version: int | None, status: SubnetStatus | None):
        if ip_version is not None:
            statement = statement.where(func.family(Subnet.cidr) == ip_version)
        if status is not None:
            statement = statement.where(Subnet.status == status.value)
        return statement

    def list(
        self,
        limit: int,
        offset: int,
        ip_version: int | None = None,
        status: SubnetStatus | None = None,
    ) -> list[Subnet]:
        statement = self._apply_filters(select(Subnet), ip_version, status)
        statement = statement.order_by(Subnet.created_at.asc(), Subnet.id.asc())
        statement = statement.limit(limit).offset(offset)
        return list(self.session.scalars(statement).all())

    def count(
        self, ip_version: int | None = None, status: SubnetStatus | None = None
    ) -> int:
        statement = self._apply_filters(
            select(func.count()).select_from(Subnet), ip_version, status
        )
        return self.session.execute(statement).scalar_one()

    def find_overlapping(self, cidr: object) -> list[Subnet]:
        statement = select(Subnet).where(Subnet.cidr.op("&&")(cidr))
        statement = statement.order_by(Subnet.created_at, Subnet.id)
        return list(self.session.scalars(statement).all())

    def update(self, subnet: Subnet, data: Mapping[str, object]) -> Subnet:
        unknown = set(data) - self._MUTABLE_FIELDS
        if unknown:
            raise ValueError(f"immutable or unknown subnet fields: {sorted(unknown)}")
        for field, value in data.items():
            setattr(subnet, field, value)
        self.session.flush()
        self.session.refresh(subnet)
        return subnet

    def delete(self, subnet: Subnet) -> None:
        self.session.delete(subnet)
        self.session.flush()

    def count_ips(self, subnet_id: UUID, status: IPAddressStatus | None = None) -> int:
        statement = (
            select(func.count())
            .select_from(IPAddress)
            .where(IPAddress.subnet_id == subnet_id)
        )
        if status is not None:
            statement = statement.where(IPAddress.status == status.value)
        return self.session.execute(statement).scalar_one()

    def utilization_counts(self, subnet_id: UUID) -> tuple[int, int]:
        statement = select(
            func.count(IPAddress.id),
            func.coalesce(
                func.sum(
                    case(
                        (IPAddress.status == IPAddressStatus.RESERVED.value, 1), else_=0
                    )
                ),
                0,
            ),
        ).where(IPAddress.subnet_id == subnet_id)
        allocated, reserved = self.session.execute(statement).one()
        return int(allocated), int(reserved)
