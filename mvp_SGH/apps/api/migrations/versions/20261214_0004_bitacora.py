from alembic import op
from app.modules.hotel.models import Bitacora

revision = "20261214_0004"
down_revision = "20261214_0003"
branch_labels = depends_on = None

def upgrade() -> None:
    Bitacora.__table__.create(op.get_bind(), checkfirst=True)

def downgrade() -> None:
    Bitacora.__table__.drop(op.get_bind())
