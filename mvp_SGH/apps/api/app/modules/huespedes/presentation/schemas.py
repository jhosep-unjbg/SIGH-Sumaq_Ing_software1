from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CrearHuespedRequest(BaseModel):
    nombre: str = Field(min_length=1)
    correo: str | None = Field(default=None, max_length=254)
    telefono: str | None = Field(default=None, max_length=30)


class HuespedResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    nombre: str
    activo: bool
    created_at: datetime
    correo: str | None = None
    telefono: str | None = None
