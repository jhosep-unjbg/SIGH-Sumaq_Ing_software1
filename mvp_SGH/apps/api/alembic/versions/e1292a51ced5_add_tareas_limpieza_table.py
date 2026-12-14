
"""add tareas limpieza table

Revision ID: e1292a51ced5
Revises: 5d818ab46288
Create Date: 2026-12-14 07:39:10.419971
"""

from alembic import op
import sqlalchemy as sa


revision = 'e1292a51ced5'
down_revision = '5d818ab46288'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'tareas_limpieza',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('habitacion_id', sa.UUID(), nullable=False),
        sa.Column('asignado_a', sa.UUID(), nullable=True),
        sa.Column('estado', sa.String(length=20), nullable=False),
        sa.Column('notas', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('completada_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'en_progreso', 'completada', 'cancelada')",
            name='ck_tareas_limpieza_estado',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'tenant_id',
            'id',
            name='uq_tareas_limpieza_tenant_id',
        ),
    )

    op.create_index(
        'ix_tareas_limpieza_tenant_created',
        'tareas_limpieza',
        ['tenant_id', 'created_at'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        'ix_tareas_limpieza_tenant_created',
        table_name='tareas_limpieza',
    )
    op.drop_table('tareas_limpieza')
