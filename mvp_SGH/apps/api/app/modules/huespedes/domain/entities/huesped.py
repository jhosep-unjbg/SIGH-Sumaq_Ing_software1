"""Entidad de dominio: Huésped."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4


@dataclass
class Huesped:
    id: UUID
    tenant_id: UUID
    nombre: str
    apellido: str
    email: Optional[str] = None
    telefono: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)

    @staticmethod
    def crear(
        tenant_id: UUID,
        nombre: str,
        apellido: str,
        email: Optional[str] = None,
        telefono: Optional[str] = None,
    ) -> "Huesped":
        return Huesped(
            id=uuid4(),
            tenant_id=tenant_id,
            nombre=nombre,
            apellido=apellido,
            email=email,
            telefono=telefono,
        )
