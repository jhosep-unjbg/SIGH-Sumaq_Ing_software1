
"""Modelo relacional de usuarios."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence import Base


class UsuarioModel(Base):
    __tablename__ = "usuarios"

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_usuarios_tenant_id",
        ),
        UniqueConstraint(
            "tenant_id",
            "email",
            name="uq_usuarios_tenant_email",
        ),
        Index(
            "ix_usuarios_tenant_created",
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
    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
    )
    nombre: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )
    rol: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    activo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )
