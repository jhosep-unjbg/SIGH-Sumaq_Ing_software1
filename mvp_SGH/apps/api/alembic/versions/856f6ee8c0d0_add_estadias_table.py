
"""add estadias table

Revision ID: 856f6ee8c0d0
Revises: 20261213_01
Create Date: 2026-12-14
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "856f6ee8c0d0"
down_revision = "20261213_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "estadias",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reserva_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("habitacion_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("huesped_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fecha_entrada", sa.Date(), nullable=False),
        sa.Column("fecha_salida", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("checked_in_at", sa.DateTime(), nullable=True),
        sa.Column("checked_out_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "fecha_salida > fecha_entrada",
            name="ck_estadias_fechas_validas",
        ),
        sa.CheckConstraint(
            "estado IN ('reservada', 'checked_in', 'checked_out', 'cancelada')",
            name="ck_estadias_estado",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "huesped_id"],
            ["huespedes.tenant_id", "huespedes.id"],
            name="fk_estadias_huesped_tenant",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "reserva_id"],
            ["reservas.tenant_id", "reservas.id"],
            name="fk_estadias_reserva_tenant",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_estadias_tenant_id",
        ),
    )

    op.create_index(
        "ix_estadias_tenant_created",
        "estadias",
        ["tenant_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_estadias_tenant_created",
        table_name="estadias",
    )
    op.drop_table("estadias")
