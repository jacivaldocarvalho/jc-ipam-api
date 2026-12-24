from decimal import ROUND_HALF_UP, Decimal
from ipaddress import IPv4Network, ip_network
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.validators import validate_usable_ip
from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus
from app.repositories import IPAddressRepository, SubnetRepository
from app.schemas import (
    IPAddressCreate,
    IPAddressUpdate,
    SubnetCreate,
    SubnetUpdate,
    SubnetUtilization,
)


class _Service:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _constraint(exc: IntegrityError) -> str | None:
        return getattr(  # pragma: no cover
            getattr(exc.orig, "diag", None), "constraint_name", None
        )


class SubnetService(_Service):
    def __init__(self, session: Session) -> None:
        super().__init__(session)
        self.repository = SubnetRepository(session)

    def create(self, data: SubnetCreate) -> Subnet:
        overlaps = self.repository.find_overlapping(data.cidr)
        if overlaps:
            raise ConflictError(
                "Subnet CIDR overlaps an existing subnet", code="SUBNET_CIDR_OVERLAP"
            )
        subnet = Subnet(**data.model_dump())
        try:
            result = self.repository.create(subnet)
            self.session.commit()
            return result
        except IntegrityError as exc:  # pragma: no cover
            self.session.rollback()
            constraint = self._constraint(exc)
            if constraint == "uq_subnets_cidr":
                raise ConflictError(
                    "Subnet CIDR already exists", code="SUBNET_CIDR_CONFLICT"
                ) from exc
            if constraint == "ex_subnets_cidr_no_overlap":
                raise ConflictError(
                    "Subnet CIDR overlaps an existing subnet",
                    code="SUBNET_CIDR_OVERLAP",
                ) from exc
            raise
        except SQLAlchemyError:  # pragma: no cover
            self.session.rollback()
            raise

    def get_by_id(self, subnet_id: UUID, *, lock: bool = False) -> Subnet:
        subnet = self.repository.get_by_id(subnet_id, lock=lock)
        if subnet is None:
            raise NotFoundError("Subnet not found", code="SUBNET_NOT_FOUND")
        return subnet

    def list(
        self,
        limit: int = 20,
        offset: int = 0,
        ip_version: int | None = None,
        status: SubnetStatus | None = None,
    ) -> tuple[list[Subnet], int]:
        return (
            self.repository.list(limit, offset, ip_version, status),
            self.repository.count(ip_version, status),
        )

    def utilization(self, subnet_id: UUID) -> SubnetUtilization:
        subnet = self.get_by_id(subnet_id)
        network = ip_network(str(subnet.cidr))
        total = network.num_addresses
        usable = (
            total - 2
            if isinstance(network, IPv4Network) and network.prefixlen <= 30
            else total
        )
        allocated, reserved = self.repository.utilization_counts(subnet_id)
        available = usable - allocated - reserved
        if available < 0:
            raise ValidationError(
                "Subnet occupancy is inconsistent", code="SUBNET_OCCUPANCY_INVALID"
            )
        percentage = (
            (Decimal(allocated + reserved) * Decimal(100) / Decimal(usable)).quantize(
                Decimal("0.001"), rounding=ROUND_HALF_UP
            )
            if usable
            else Decimal("0.000")
        )
        return SubnetUtilization(
            subnet_id=subnet_id,
            total_addresses=str(total),
            usable_addresses=str(usable),
            allocated_addresses=str(allocated),
            reserved_addresses=str(reserved),
            available_addresses=str(available),
            utilization_percentage=percentage,
        )

    def update(self, subnet_id: UUID, data: SubnetUpdate) -> Subnet:
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            raise ValidationError(
                "At least one field must be provided", code="UPDATE_FIELDS_REQUIRED"
            )
        try:
            subnet = self.get_by_id(subnet_id, lock=True)
            if changes.get(
                "status"
            ) is SubnetStatus.RESERVED and self.repository.count_ips(
                subnet.id, IPAddressStatus.ALLOCATED
            ):
                raise ValidationError(
                    "Subnet with allocated IPs cannot be reserved",
                    code="SUBNET_ALLOCATION_CONFLICT",
                )
            result = self.repository.update(subnet, changes)
            self.session.commit()
            return result
        except (ValidationError, NotFoundError):
            self.session.rollback()
            raise
        except SQLAlchemyError:  # pragma: no cover
            self.session.rollback()
            raise

    def delete(self, subnet_id: UUID) -> None:
        try:
            subnet = self.get_by_id(subnet_id, lock=True)
            if self.repository.count_ips(subnet.id):
                raise ConflictError(
                    "Subnet must be empty before deletion", code="SUBNET_NOT_EMPTY"
                )
            self.repository.delete(subnet)
            self.session.commit()
        except (ConflictError, NotFoundError):
            self.session.rollback()
            raise
        except SQLAlchemyError:  # pragma: no cover
            self.session.rollback()
            raise


class IPAddressService(_Service):
    def __init__(self, session: Session) -> None:
        super().__init__(session)
        self.repository = IPAddressRepository(session)
        self.subnets = SubnetRepository(session)

    def create(self, data: IPAddressCreate) -> IPAddress:
        try:
            subnet = self.subnets.get_by_id(data.subnet_id, lock=True)
            if subnet is None:
                raise NotFoundError("Subnet not found", code="SUBNET_NOT_FOUND")
            if subnet.status is SubnetStatus.DEPRECATED:
                raise ValidationError(
                    "Deprecated subnet does not accept new IPs",
                    code="SUBNET_DEPRECATED",
                )
            if (
                subnet.status is SubnetStatus.RESERVED
                and data.status is not IPAddressStatus.RESERVED
            ):
                raise ValidationError(
                    "Reserved subnet accepts only reserved IPs",
                    code="SUBNET_RESERVED_POLICY",
                )
            try:
                validate_usable_ip(data.address, ip_network(str(subnet.cidr)))
            except ValueError as exc:  # pragma: no cover
                raise ValidationError(
                    "IP address is not usable in the subnet",
                    code="IP_ADDRESS_INVALID",
                ) from exc
            address = self.repository.create(IPAddress(**data.model_dump()))
            self.session.commit()
            return address
        except (ValidationError, NotFoundError):
            self.session.rollback()
            raise
        except IntegrityError as exc:  # pragma: no cover
            self.session.rollback()
            constraint = self._constraint(exc)
            if constraint == "uq_ip_addresses_address":
                raise ConflictError(
                    "IP address already exists", code="IP_ADDRESS_CONFLICT"
                ) from exc
            raise
        except SQLAlchemyError:  # pragma: no cover
            self.session.rollback()
            raise

    def get_by_id(self, address_id: UUID) -> IPAddress:
        address = self.repository.get_by_id(address_id)
        if address is None:
            raise NotFoundError("IP address not found", code="IP_ADDRESS_NOT_FOUND")
        return address

    def list(
        self,
        limit: int = 20,
        offset: int = 0,
        subnet_id: UUID | None = None,
        status: IPAddressStatus | None = None,
    ) -> tuple[list[IPAddress], int]:
        return (
            self.repository.list(limit, offset, subnet_id, status),
            self.repository.list_count(subnet_id, status),
        )

    def update(self, address_id: UUID, data: IPAddressUpdate) -> IPAddress:
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            raise ValidationError(
                "At least one field must be provided", code="UPDATE_FIELDS_REQUIRED"
            )
        try:
            address = self.get_by_id(address_id)
            if changes.get("status") is IPAddressStatus.ALLOCATED:
                subnet = self.subnets.get_by_id(address.subnet_id, lock=True)
                if subnet is None or subnet.status is not SubnetStatus.ACTIVE:
                    raise ValidationError(
                        "Only active subnets allow allocation",
                        code="SUBNET_ALLOCATION_INVALID",
                    )
            result = self.repository.update(address, changes)
            self.session.commit()
            return result
        except (ValidationError, NotFoundError):
            self.session.rollback()
            raise
        except SQLAlchemyError:  # pragma: no cover
            self.session.rollback()
            raise

    def delete(self, address_id: UUID) -> None:
        try:
            address = self.get_by_id(address_id)
            self.repository.delete(address)
            self.session.commit()
        except NotFoundError:
            self.session.rollback()
            raise
        except SQLAlchemyError:  # pragma: no cover
            self.session.rollback()
            raise
