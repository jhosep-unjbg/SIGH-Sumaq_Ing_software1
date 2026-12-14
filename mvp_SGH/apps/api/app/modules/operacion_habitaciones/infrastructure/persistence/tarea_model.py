
"""Modelo relacional de tareas de limpieza."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence import Base


class TareaModel(Base):
    __tablename__ = "tareas_limpieza"

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_tareas_limpieza_tenant_id",
        ),
        CheckConstraint(
            "estado IN ('pendiente', 'en_progreso', 'completada', 'cancelada')",
            name="ck_tareas_limpieza_estado",
        ),
        Index(
            "ix_tareas_limpieza_tenant_created",
            "tenant_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    habitacion_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    asignado_a: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    estado: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    notas: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )
    completada_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
    )
