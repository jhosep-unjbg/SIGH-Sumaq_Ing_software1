"""Esquemas HTTP de Huéspedes."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class CrearHuespedRequest(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    apellido: str = Field(min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, max_length=254)
    telefono: Optional[str] = Field(default=None, max_length=30)


class HuespedResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    nombre: str
    apellido: str
    email: Optional[str]
    telefono: Optional[str]
    created_at: datetime
