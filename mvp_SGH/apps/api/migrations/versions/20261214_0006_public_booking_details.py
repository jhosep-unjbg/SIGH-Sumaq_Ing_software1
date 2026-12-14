from alembic import op
import sqlalchemy as sa

revision = "20261214_0006"
down_revision = "20261214_0005"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("huespedes", sa.Column("correo", sa.String(length=254), nullable=True))
    op.add_column("huespedes", sa.Column("telefono", sa.String(length=30), nullable=True))
    op.add_column(
        "reservas",
        sa.Column("numero_huespedes", sa.Integer(), server_default="1", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("reservas", "numero_huespedes")
    op.drop_column("huespedes", "telefono")
    op.drop_column("huespedes", "correo")
