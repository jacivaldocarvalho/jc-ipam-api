from sqlalchemy import Enum, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import CIDR, INET, ExcludeConstraint

from app.db.base import Base
from app.models import IPAddress, IPAddressStatus, Subnet, SubnetStatus


def test_models_are_registered_and_have_expected_columns():
    assert {"subnets", "ip_addresses"} <= Base.metadata.tables.keys()
    assert set(Subnet.__table__.columns.keys()) == {
        "id",
        "name",
        "cidr",
        "description",
        "location",
        "status",
        "created_at",
        "updated_at",
    }
    assert set(IPAddress.__table__.columns.keys()) == {
        "id",
        "subnet_id",
        "address",
        "hostname",
        "description",
        "status",
        "created_at",
        "updated_at",
    }


def test_native_postgresql_types_and_lengths():
    assert isinstance(Subnet.__table__.c.cidr.type, CIDR)
    assert isinstance(IPAddress.__table__.c.address.type, INET)
    assert isinstance(Subnet.__table__.c.status.type, Enum)
    assert Subnet.__table__.c.name.type.length == 255
    assert IPAddress.__table__.c.hostname.type.length == 255
    assert Subnet.__table__.c.created_at.type.timezone is True


def test_defaults_and_nullability():
    assert Subnet.__table__.c.status.default.arg is SubnetStatus.ACTIVE
    assert IPAddress.__table__.c.status.default.arg is IPAddressStatus.ALLOCATED
    assert Subnet.__table__.c.id.default.arg
    assert IPAddress.__table__.c.id.default.arg
    assert IPAddress.__table__.c.subnet_id.nullable is False
    assert Subnet.__table__.c.description.nullable is True


def test_named_constraints_and_indexes():
    subnet_constraints = {
        constraint.name for constraint in Subnet.__table__.constraints
    }
    assert "ex_subnets_cidr_no_overlap" in subnet_constraints
    assert "ck_subnets_cidr_valid_mask" in subnet_constraints
    exclude = next(
        constraint
        for constraint in Subnet.__table__.constraints
        if isinstance(constraint, ExcludeConstraint)
    )
    assert exclude.where is None
    assert exclude.ops == {"cidr": "inet_ops"}
    assert len(exclude._render_exprs) == 1
    assert str(exclude._render_exprs[0][0]) == "subnets.cidr"
    assert exclude._render_exprs[0][1] == "cidr"
    assert exclude._render_exprs[0][2] == "&&"

    ip_constraints = {constraint.name for constraint in IPAddress.__table__.constraints}
    assert "ck_ip_addresses_host_only" in ip_constraints
    assert "ix_ip_addresses_subnet_id" in {
        index.name for index in IPAddress.__table__.indexes
    }
    unique_columns = {
        tuple(constraint.columns.keys())
        for constraint in IPAddress.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert ("address",) in unique_columns


def test_foreign_key_and_relationship_have_restrict_without_delete_cascade():
    foreign_key = next(iter(IPAddress.__table__.c.subnet_id.foreign_keys))
    assert isinstance(foreign_key, ForeignKey)
    assert foreign_key.ondelete == "RESTRICT"
    assert IPAddress.subnet.property.back_populates == "ip_addresses"
    assert Subnet.ip_addresses.property.back_populates == "subnet"
    assert not IPAddress.subnet.property.cascade.delete
    assert not Subnet.ip_addresses.property.cascade.delete
