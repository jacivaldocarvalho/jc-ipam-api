"""create subnets and ip addresses

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    subnet_status = postgresql.ENUM(
        "active", "reserved", "deprecated", name="subnet_status"
    )
    ip_address_status = postgresql.ENUM(
        "allocated", "reserved", name="ip_address_status"
    )
    subnet_status.create(op.get_bind(), checkfirst=True)
    ip_address_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "subnets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("cidr", postgresql.CIDR(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "active",
                "reserved",
                "deprecated",
                name="subnet_status",
                create_type=False,
            ),
            server_default="active",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_subnets"),
        sa.UniqueConstraint("cidr", name="uq_subnets_cidr"),
        sa.CheckConstraint(
            "masklen(cidr) BETWEEN 0 AND 128", name="ck_subnets_cidr_valid_mask"
        ),
    )
    op.create_exclude_constraint(
        "ex_subnets_cidr_no_overlap",
        "subnets",
        ("cidr", "&&"),
        using="gist",
        ops={"cidr": "inet_ops"},
    )

    op.create_table(
        "ip_addresses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("subnet_id", sa.Uuid(), nullable=False),
        sa.Column("address", postgresql.INET(), nullable=False),
        sa.Column("hostname", sa.String(length=255), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "allocated", "reserved", name="ip_address_status", create_type=False
            ),
            server_default="allocated",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ip_addresses"),
        sa.UniqueConstraint("address", name="uq_ip_addresses_address"),
        sa.ForeignKeyConstraint(
            ["subnet_id"],
            ["subnets.id"],
            name="fk_ip_addresses_subnet_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "(family(address) = 4 AND masklen(address) = 32) OR "
            "(family(address) = 6 AND masklen(address) = 128)",
            name="ck_ip_addresses_host_only",
        ),
    )
    op.create_index("ix_ip_addresses_subnet_id", "ip_addresses", ["subnet_id"])


def downgrade() -> None:
    op.drop_index("ix_ip_addresses_subnet_id", table_name="ip_addresses")
    op.drop_table("ip_addresses")
    op.execute(
        sa.text("ALTER TABLE subnets DROP CONSTRAINT ex_subnets_cidr_no_overlap")
    )
    op.drop_table("subnets")
    op.get_bind().execute(sa.text("DROP TYPE ip_address_status"))
    op.get_bind().execute(sa.text("DROP TYPE subnet_status"))
