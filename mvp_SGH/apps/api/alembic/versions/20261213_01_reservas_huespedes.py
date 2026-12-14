"""Create tenant-scoped guests and reservations.

Revision ID: 20261213_01
Revises:
Create Date: 2026-12-13
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261213_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "huespedes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("apellido", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("telefono", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "email", name="uq_huespedes_tenant_email"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_huespedes_tenant_id"),
    )
    op.create_index("ix_huespedes_tenant", "huespedes", ["tenant_id"])

    op.create_table(
        "reservas",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("habitacion_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("huesped_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fecha_entrada", sa.Date(), nullable=False),
        sa.Column("fecha_salida", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("precio_total", sa.Numeric(12, 2), nullable=False),
        sa.Column("moneda", sa.String(length=3), nullable=False),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "fecha_salida > fecha_entrada",
            name="ck_reservas_fechas_validas",
        ),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'confirmada', 'cancelada', 'checked_in', "
            "'checked_out', 'no_show')",
            name="ck_reservas_estado",
        ),
        sa.CheckConstraint("precio_total >= 0", name="ck_reservas_precio_no_negativo"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "huesped_id"],
            ["huespedes.tenant_id", "huespedes.id"],
            name="fk_reservas_huesped_tenant",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_reservas_tenant_id"),
    )
    op.create_index("ix_reservas_tenant_created", "reservas", ["tenant_id", "created_at"])
    op.execute(
        """
        ALTER TABLE reservas
        ADD CONSTRAINT reservas_habitacion_fechas_no_solapadas
        EXCLUDE USING gist (
            tenant_id WITH =,
            habitacion_id WITH =,
            daterange(fecha_entrada, fecha_salida, '[)') WITH &&
        )
        WHERE (estado NOT IN ('cancelada', 'checked_out', 'no_show'))
        """
    )


def downgrade() -> None:
    op.drop_table("reservas")
    op.drop_index("ix_huespedes_tenant", table_name="huespedes")
    op.drop_table("huespedes")
