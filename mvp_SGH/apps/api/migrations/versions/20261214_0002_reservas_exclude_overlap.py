"""Impedir solape de reservas activas por habitación y tenant.

Revision ID: 20261214_0002
Revises: 20261121_0001
Create Date: 2026-12-14

Garantiza a nivel de base de datos que dos reservas del mismo tenant y
habitación no puedan compartir noches mientras estén en un estado que
bloquea inventario (pendiente, confirmada, checked_in).

El rango de noches es medio abierto [fecha_entrada, fecha_salida).
"""

from typing import Sequence, Union

from alembic import op


revision: str = "20261214_0002"
down_revision: Union[str, None] = "20261121_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CONSTRAINT_NAME = "ex_reservas_sin_solape"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        f"""
        ALTER TABLE reservas
        ADD CONSTRAINT {CONSTRAINT_NAME}
        EXCLUDE USING gist (
            tenant_id WITH =,
            habitacion_id WITH =,
            daterange(fecha_entrada, fecha_salida, '[)') WITH &&
        )
        WHERE (estado NOT IN ('cancelada', 'checked_out', 'no_show'))
        """
    )


def downgrade() -> None:
    op.execute(f"ALTER TABLE reservas DROP CONSTRAINT IF EXISTS {CONSTRAINT_NAME}")
