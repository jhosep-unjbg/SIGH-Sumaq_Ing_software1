from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class CrearHuespedDTO:
    nombre: str
    correo: str | None = None
    telefono: str | None = None


@dataclass(frozen=True)
class HuespedResponseDTO:
    id: UUID
    tenant_id: UUID
    nombre: str
    activo: bool
    created_at: datetime
    correo: str | None = None
    telefono: str | None = None
