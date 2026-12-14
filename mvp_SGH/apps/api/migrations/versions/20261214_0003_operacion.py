from alembic import op
from app.infrastructure.database import Base
from app.modules.hotel import models

revision = "20261214_0003"
down_revision = "20261214_0002"
branch_labels = depends_on = None
NAMES = ["tenants", "usuarios", "tipos_habitacion", "habitaciones", "estadias", "cargos",
         "pagos", "productos", "consumos", "tareas_limpieza"]

def upgrade() -> None:
    Base.metadata.create_all(op.get_bind(), tables=[Base.metadata.tables[n] for n in NAMES])
    # NOT VALID: no rompe reservas antiguas con habitaciones inventadas
    op.execute("ALTER TABLE reservas ADD CONSTRAINT fk_reservas_habitacion "
               "FOREIGN KEY (habitacion_id) REFERENCES habitaciones(id) NOT VALID")

def downgrade() -> None:
    op.drop_constraint("fk_reservas_habitacion", "reservas")
    Base.metadata.drop_all(op.get_bind(), tables=[Base.metadata.tables[n] for n in NAMES])
