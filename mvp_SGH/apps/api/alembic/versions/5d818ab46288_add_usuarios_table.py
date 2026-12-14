
"""add usuarios table

Revision ID: 5d818ab46288
Revises: 856f6ee8c0d0
Create Date: 2026-12-14 05:53:53.427434
"""

from alembic import op
import sqlalchemy as sa


revision = "5d818ab46288"
down_revision = "856f6ee8c0d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("rol", sa.String(length=20), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "email",
            name="uq_usuarios_tenant_email",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_usuarios_tenant_id",
        ),
    )

    op.create_index(
        "ix_usuarios_tenant_created",
        "usuarios",
        ["tenant_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_usuarios_tenant_created",
        table_name="usuarios",
    )
    op.drop_table("usuarios")
