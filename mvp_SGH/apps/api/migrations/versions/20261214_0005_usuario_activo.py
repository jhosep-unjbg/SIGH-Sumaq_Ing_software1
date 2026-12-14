from alembic import op

revision = "20261214_0005"
down_revision = "20261214_0004"
branch_labels = depends_on = None

def upgrade() -> None:
    # 0003 crea desde los modelos actuales: en bases nuevas la columna ya existe
    op.execute("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true")

def downgrade() -> None:
    op.drop_column("usuarios", "activo")
