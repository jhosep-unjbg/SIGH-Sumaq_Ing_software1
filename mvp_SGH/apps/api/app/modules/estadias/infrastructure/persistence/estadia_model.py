
"""Modelo relacional de estadías."""

from datetime import date, datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence import Base


class EstadiaModel(Base):
    __tablename__ = "estadias"

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "reserva_id"],
            ["reservas.tenant_id", "reservas.id"],
            name="fk_estadias_reserva_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "huesped_id"],
            ["huespedes.tenant_id", "huespedes.id"],
            name="fk_estadias_huesped_tenant",
        ),
        UniqueConstraint("tenant_id", "id", name="uq_estadias_tenant_id"),
        CheckConstraint(
            "fecha_salida > fecha_entrada",
            name="ck_estadias_fechas_validas",
        ),
        CheckConstraint(
            "estado IN ('reservada', 'checked_in', 'checked_out', 'cancelada')",
            name="ck_estadias_estado",
        ),
        Index("ix_estadias_tenant_created", "tenant_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), primary_key=True
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )
    reserva_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )
    habitacion_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )
    huesped_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )

    fecha_entrada: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_salida: Mapped[date] = mapped_column(Date, nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    checked_in_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )
    checked_out_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )
